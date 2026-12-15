using System.Text.Json;
using AuditService.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.ChangeTracking;
using Microsoft.EntityFrameworkCore.Storage.ValueConversion;

namespace AuditService.Data;

public class AuditDbContext : DbContext
{
    public AuditDbContext(DbContextOptions<AuditDbContext> options) : base(options)
    {
    }

    public DbSet<TrainingRoundAudit> TrainingRounds => Set<TrainingRoundAudit>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        var stringListConverter = new ValueConverter<List<string>, string>(
            v => JsonSerializer.Serialize(v, (JsonSerializerOptions?)null),
            v => JsonSerializer.Deserialize<List<string>>(v, (JsonSerializerOptions?)null) ?? new List<string>()
        );

        var stringListComparer = new ValueComparer<List<string>>(
            (c1, c2) => (c1 ?? new()).SequenceEqual(c2 ?? new()),
            c => c.Aggregate(0, (a, v) => HashCode.Combine(a, v.GetHashCode())),
            c => c.ToList()
        );

        var metricsConverter = new ValueConverter<Dictionary<string, double>, string>(
            v => JsonSerializer.Serialize(v, (JsonSerializerOptions?)null),
            v => JsonSerializer.Deserialize<Dictionary<string, double>>(v, (JsonSerializerOptions?)null) ?? new Dictionary<string, double>()
        );

        var metricsComparer = new ValueComparer<Dictionary<string, double>>(
            (d1, d2) => (d1 ?? new()).Count == (d2 ?? new()).Count && !(d1 ?? new()).Except(d2 ?? new()).Any(),
            d => d.Aggregate(0, (a, kv) => HashCode.Combine(a, kv.Key.GetHashCode(), kv.Value.GetHashCode())),
            d => new Dictionary<string, double>(d)
        );

        modelBuilder.Entity<TrainingRoundAudit>(entity =>
        {
            entity.ToTable("training_rounds");
            entity.HasKey(e => e.Id);

            entity.Property(e => e.RunId)
                .IsRequired()
                .HasMaxLength(128);

            entity.Property(e => e.RoundNumber)
                .IsRequired();

            entity.Property(e => e.ParticipatingClientIds)
                .HasConversion(stringListConverter)
                .Metadata.SetValueComparer(stringListComparer);

            entity.Property(e => e.ClientCount)
                .IsRequired();

            entity.Property(e => e.Metrics)
                .HasConversion(metricsConverter)
                .Metadata.SetValueComparer(metricsComparer);

            entity.Property(e => e.RecordedAtUtc)
                .IsRequired();

            // Guarantees at most one audit record per (RunId, RoundNumber)
            entity.HasIndex(e => new { e.RunId, e.RoundNumber })
                .IsUnique();
        });
    }
}
