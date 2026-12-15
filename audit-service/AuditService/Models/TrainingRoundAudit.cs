namespace AuditService.Models;

/// <summary>
/// Persisted audit record for one aggregated federated learning round.
/// Stores only round metadata and aggregate metrics — never patient data or model weights.
/// </summary>
public class TrainingRoundAudit
{
    public int Id { get; set; }

    public string RunId { get; set; } = string.Empty;

    public int RoundNumber { get; set; }

    public List<string> ParticipatingClientIds { get; set; } = new();

    public int ClientCount { get; set; }

    public Dictionary<string, double> Metrics { get; set; } = new();

    public DateTime RecordedAtUtc { get; set; }
}
