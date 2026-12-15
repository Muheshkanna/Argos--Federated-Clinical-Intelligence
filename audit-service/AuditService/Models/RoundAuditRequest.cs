using System.Text.Json;
using System.Text.Json.Serialization;

namespace AuditService.Models;

/// <summary>
/// Request payload for recording an aggregated federated training round.
/// Unknown top-level properties are captured in ExtraFields and rejected during validation.
/// </summary>
public class RoundAuditRequest
{
    public string? RunId { get; set; }

    public int RoundNumber { get; set; }

    public List<string>? ParticipatingClientIds { get; set; }

    public int ClientCount { get; set; }

    public Dictionary<string, double>? Metrics { get; set; }

    public DateTime? TimestampUtc { get; set; }

    [JsonExtensionData]
    public Dictionary<string, JsonElement>? ExtraFields { get; set; }
}

/// <summary>
/// Response DTO returned by GET /api/rounds and POST /api/rounds.
/// </summary>
public record RoundAuditResponse(
    int Id,
    string RunId,
    int RoundNumber,
    List<string> ParticipatingClientIds,
    int ClientCount,
    Dictionary<string, double> Metrics,
    DateTime RecordedAtUtc
)
{
    public static RoundAuditResponse FromEntity(TrainingRoundAudit entity) => new(
        entity.Id,
        entity.RunId,
        entity.RoundNumber,
        entity.ParticipatingClientIds,
        entity.ClientCount,
        entity.Metrics,
        DateTime.SpecifyKind(entity.RecordedAtUtc, DateTimeKind.Utc)
    );
}
