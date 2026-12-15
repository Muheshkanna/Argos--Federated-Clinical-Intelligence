using System.Security.Cryptography;
using System.Text;
using AuditService.Data;
using AuditService.Models;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

LoadDotEnvIfPresent();

var builder = WebApplication.CreateBuilder(args);

// Default local/container URL to port 8090 unless overridden by ASPNETCORE_URLS
if (string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("ASPNETCORE_URLS")))
{
    builder.WebHost.UseUrls("http://0.0.0.0:8090");
}

var connectionString =
    Environment.GetEnvironmentVariable("ConnectionStrings__AuditDb")
    ?? builder.Configuration.GetConnectionString("AuditDb")
    ?? "Data Source=audit.db";

// Ensure SQLite parent directory exists (e.g. /data/audit.db in Docker)
var sqliteBuilder = new SqliteConnectionStringBuilder(connectionString);
if (!string.IsNullOrWhiteSpace(sqliteBuilder.DataSource) && sqliteBuilder.DataSource != ":memory:")
{
    var dbDir = Path.GetDirectoryName(Path.GetFullPath(sqliteBuilder.DataSource));
    if (!string.IsNullOrWhiteSpace(dbDir))
    {
        Directory.CreateDirectory(dbDir);
    }
}

builder.Services.AddDbContext<AuditDbContext>(options =>
    options.UseSqlite(connectionString));

var app = builder.Build();

using (var scope = app.Services.CreateScope())
{
    var db = scope.ServiceProvider.GetRequiredService<AuditDbContext>();
    db.Database.EnsureCreated();
}

string[] forbiddenKeywords =
{
    "patient", "ssn", "mrn", "dob", "birth", "vitals", "labs",
    "clinical_note", "notes", "diagnosis", "symptom", "xray", "image",
    "weight", "weights", "gradient", "gradients", "parameter", "parameters",
    "tensor", "tensors", "state_dict", "ndarray"
};

app.MapGet("/api/health", async (AuditDbContext db) =>
{
    try
    {
        var canConnect = await db.Database.CanConnectAsync();
        if (!canConnect)
        {
            return Results.Problem("SQLite database is unreachable.", statusCode: StatusCodes.Status503ServiceUnavailable);
        }

        return Results.Ok(new
        {
            status = "healthy",
            service = "argos-audit-service",
            database = "sqlite",
            timestampUtc = DateTime.UtcNow
        });
    }
    catch (Exception ex)
    {
        return Results.Problem($"Health check failed: {ex.Message}", statusCode: StatusCodes.Status503ServiceUnavailable);
    }
});

app.MapGet("/api/rounds", async (AuditDbContext db, string? runId, int? limit) =>
{
    var maxRows = Math.Clamp(limit ?? 100, 1, 500);
    IQueryable<TrainingRoundAudit> query = db.TrainingRounds.AsNoTracking();

    if (!string.IsNullOrWhiteSpace(runId))
    {
        var trimmedRunId = runId.Trim();
        query = query.Where(r => r.RunId == trimmedRunId);
    }

    var rows = await query
        .OrderByDescending(r => r.RecordedAtUtc)
        .ThenByDescending(r => r.RoundNumber)
        .Take(maxRows)
        .ToListAsync();

    return Results.Ok(rows.Select(RoundAuditResponse.FromEntity));
});

app.MapPost("/api/rounds", async (HttpContext httpContext, AuditDbContext db, RoundAuditRequest request) =>
{
    var configuredKey = Environment.GetEnvironmentVariable("AUDIT_API_KEY")
        ?? app.Configuration["AUDIT_API_KEY"];

    if (string.IsNullOrWhiteSpace(configuredKey))
    {
        return Results.Problem("AUDIT_API_KEY is not configured.", statusCode: StatusCodes.Status503ServiceUnavailable);
    }

    if (!httpContext.Request.Headers.TryGetValue("X-Api-Key", out var providedValues))
    {
        return Results.Unauthorized();
    }

    var providedKey = providedValues.ToString();
    if (!KeysMatch(configuredKey, providedKey))
    {
        return Results.Unauthorized();
    }

    var validationErrors = ValidateRequest(request, forbiddenKeywords);
    if (validationErrors.Count > 0)
    {
        return Results.ValidationProblem(validationErrors);
    }

    var normalizedRunId = request.RunId!.Trim();
    var normalizedClients = request.ParticipatingClientIds!
        .Select(c => c.Trim())
        .ToList();

    var existing = await db.TrainingRounds
        .AsNoTracking()
        .FirstOrDefaultAsync(r => r.RunId == normalizedRunId && r.RoundNumber == request.RoundNumber);

    if (existing is not null)
    {
        return Results.Ok(RoundAuditResponse.FromEntity(existing));
    }

    var timestamp = request.TimestampUtc.HasValue
        ? (request.TimestampUtc.Value.Kind == DateTimeKind.Utc
            ? request.TimestampUtc.Value
            : request.TimestampUtc.Value.ToUniversalTime())
        : DateTime.UtcNow;

    var entity = new TrainingRoundAudit
    {
        RunId = normalizedRunId,
        RoundNumber = request.RoundNumber,
        ParticipatingClientIds = normalizedClients,
        ClientCount = request.ClientCount,
        Metrics = new Dictionary<string, double>(request.Metrics!),
        RecordedAtUtc = timestamp
    };

    db.TrainingRounds.Add(entity);

    try
    {
        await db.SaveChangesAsync();
        return Results.Created($"/api/rounds/{entity.Id}", RoundAuditResponse.FromEntity(entity));
    }
    catch (DbUpdateException)
    {
        // Idempotent fallback if a concurrent request inserted the same (RunId, RoundNumber)
        db.Entry(entity).State = EntityState.Detached;
        var raceWinner = await db.TrainingRounds
            .AsNoTracking()
            .FirstOrDefaultAsync(r => r.RunId == normalizedRunId && r.RoundNumber == request.RoundNumber);

        if (raceWinner is not null)
        {
            return Results.Ok(RoundAuditResponse.FromEntity(raceWinner));
        }

        throw;
    }
});

app.Run();

static bool KeysMatch(string expected, string provided)
{
    var expectedBytes = Encoding.UTF8.GetBytes(expected);
    var providedBytes = Encoding.UTF8.GetBytes(provided);
    return expectedBytes.Length == providedBytes.Length
        && CryptographicOperations.FixedTimeEquals(expectedBytes, providedBytes);
}

static Dictionary<string, string[]> ValidateRequest(RoundAuditRequest request, string[] forbiddenKeywords)
{
    var errors = new Dictionary<string, string[]>();

    if (request.ExtraFields is { Count: > 0 })
    {
        errors["payload"] = new[]
        {
            $"Unexpected fields are not allowed (patient data and model weights are forbidden): {string.Join(", ", request.ExtraFields.Keys)}"
        };
    }

    if (string.IsNullOrWhiteSpace(request.RunId) || request.RunId.Trim().Length > 128)
    {
        errors["runId"] = new[] { "runId is required and must be 1 to 128 characters." };
    }

    if (request.RoundNumber < 1)
    {
        errors["roundNumber"] = new[] { "roundNumber must be >= 1." };
    }

    if (request.ParticipatingClientIds is null)
    {
        errors["participatingClientIds"] = new[] { "participatingClientIds is required." };
    }
    else
    {
        if (request.ParticipatingClientIds.Any(string.IsNullOrWhiteSpace))
        {
            errors["participatingClientIds"] = new[] { "participatingClientIds cannot contain blank values." };
        }
        else if (request.ParticipatingClientIds.Any(id => ContainsForbiddenKeyword(id, forbiddenKeywords)))
        {
            errors["participatingClientIds"] = new[] { "participatingClientIds cannot contain patient or weight identifiers." };
        }

        if (request.ClientCount != request.ParticipatingClientIds.Count)
        {
            errors["clientCount"] = new[] { "clientCount must match participatingClientIds length." };
        }
    }

    if (request.ClientCount < 0)
    {
        errors["clientCount"] = new[] { "clientCount must be >= 0." };
    }

    if (request.Metrics is null)
    {
        errors["metrics"] = new[] { "metrics object is required." };
    }
    else
    {
        foreach (var (key, value) in request.Metrics)
        {
            if (string.IsNullOrWhiteSpace(key) || ContainsForbiddenKeyword(key, forbiddenKeywords))
            {
                errors["metrics"] = new[] { $"Metric key '{key}' is invalid or references forbidden patient/weight data." };
                break;
            }

            if (!double.IsFinite(value))
            {
                errors["metrics"] = new[] { $"Metric '{key}' must be a finite number." };
                break;
            }
        }
    }

    return errors;
}

static bool ContainsForbiddenKeyword(string input, string[] forbiddenKeywords)
{
    var lower = input.Trim().ToLowerInvariant();
    return forbiddenKeywords.Any(kw => lower.Contains(kw, StringComparison.Ordinal));
}

static void LoadDotEnvIfPresent()
{
    // Search current directory and parent directories (up to 3 levels) for a local .env file
    var dir = new DirectoryInfo(Directory.GetCurrentDirectory());
    for (var i = 0; i < 4 && dir is not null; i++, dir = dir.Parent)
    {
        var envPath = Path.Combine(dir.FullName, ".env");
        if (!File.Exists(envPath))
        {
            continue;
        }

        foreach (var rawLine in File.ReadAllLines(envPath))
        {
            var line = rawLine.Trim();
            if (string.IsNullOrEmpty(line) || line.StartsWith('#'))
            {
                continue;
            }

            var sepIndex = line.IndexOf('=');
            if (sepIndex <= 0)
            {
                continue;
            }

            var key = line[..sepIndex].Trim();
            var value = line[(sepIndex + 1)..].Trim().Trim('"', '\'');
            if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable(key)))
            {
                Environment.SetEnvironmentVariable(key, value);
            }
        }
        break;
    }
}

public partial class Program { }
