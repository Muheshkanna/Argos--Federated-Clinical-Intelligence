using System.Net;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using AuditService.Models;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace AuditService.Tests;

public class AuditApiFactory : WebApplicationFactory<Program>, IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"argos-audit-test-{Guid.NewGuid():N}.db");
    private readonly string? _previousApiKey = Environment.GetEnvironmentVariable("AUDIT_API_KEY");
    private readonly string? _previousConnStr = Environment.GetEnvironmentVariable("ConnectionStrings__AuditDb");

    public const string TestApiKey = "test-audit-api-key-12345";

    public AuditApiFactory()
    {
        Environment.SetEnvironmentVariable("AUDIT_API_KEY", TestApiKey);
        Environment.SetEnvironmentVariable("ConnectionStrings__AuditDb", $"Data Source={_dbPath}");
    }

    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.ConfigureAppConfiguration((_, config) =>
        {
            config.AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["ConnectionStrings:AuditDb"] = $"Data Source={_dbPath}",
                ["AUDIT_API_KEY"] = TestApiKey
            });
        });
    }

    public new void Dispose()
    {
        base.Dispose();
        Environment.SetEnvironmentVariable("AUDIT_API_KEY", _previousApiKey);
        Environment.SetEnvironmentVariable("ConnectionStrings__AuditDb", _previousConnStr);
        SqliteConnection.ClearAllPools();
        if (File.Exists(_dbPath))
        {
            try { File.Delete(_dbPath); } catch { /* ignore locked temp cleanup */ }
        }
    }
}

public class RoundsApiTests : IClassFixture<AuditApiFactory>
{
    private readonly HttpClient _client;

    public RoundsApiTests(AuditApiFactory factory)
    {
        _client = factory.CreateClient();
    }

    [Fact]
    public async Task HealthEndpoint_ReturnsHealthyAndSqlite()
    {
        var response = await _client.GetAsync("/api/health");
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);

        var body = await response.Content.ReadFromJsonAsync<JsonElement>();
        Assert.Equal("healthy", body.GetProperty("status").GetString());
        Assert.Equal("sqlite", body.GetProperty("database").GetString());
    }

    [Fact]
    public async Task PostRound_WithoutApiKey_ReturnsUnauthorized()
    {
        var payload = new
        {
            runId = "run-auth-test",
            roundNumber = 1,
            participatingClientIds = new[] { "hospital_1", "hospital_2" },
            clientCount = 2,
            metrics = new { global_accuracy = 0.86, global_loss = 0.25 }
        };

        var response = await _client.PostAsJsonAsync("/api/rounds", payload);
        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }

    [Fact]
    public async Task PostRound_WithWrongApiKey_ReturnsUnauthorized()
    {
        using var req = new HttpRequestMessage(HttpMethod.Post, "/api/rounds")
        {
            Content = JsonContent.Create(new
            {
                runId = "run-bad-key",
                roundNumber = 1,
                participatingClientIds = new[] { "hospital_1" },
                clientCount = 1,
                metrics = new { global_loss = 0.3 }
            })
        };
        req.Headers.Add("X-Api-Key", "wrong-key");

        var response = await _client.SendAsync(req);
        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }

    [Fact]
    public async Task PostRound_ValidPayload_IsCreatedAndIdempotentOnRepeat()
    {
        var payload = new
        {
            runId = "run-idempotent-1",
            roundNumber = 1,
            participatingClientIds = new[] { "hospital_1", "hospital_2", "hospital_3" },
            clientCount = 3,
            metrics = new { global_accuracy = 0.86, global_loss = 0.25, nodes_quarantined = 0.0 }
        };

        using var firstReq = CreateAuthedPost(payload);
        var firstResp = await _client.SendAsync(firstReq);
        Assert.Equal(HttpStatusCode.Created, firstResp.StatusCode);
        var firstBody = await firstResp.Content.ReadFromJsonAsync<RoundAuditResponse>();
        Assert.NotNull(firstBody);
        Assert.Equal("run-idempotent-1", firstBody!.RunId);
        Assert.Equal(1, firstBody.RoundNumber);
        Assert.Equal(3, firstBody.ClientCount);
        Assert.Equal(new[] { "hospital_1", "hospital_2", "hospital_3" }, firstBody.ParticipatingClientIds);

        // Repeat identical POST -> must return 200 OK with the same record and not create a duplicate
        using var repeatReq = CreateAuthedPost(payload);
        var repeatResp = await _client.SendAsync(repeatReq);
        Assert.Equal(HttpStatusCode.OK, repeatResp.StatusCode);
        var repeatBody = await repeatResp.Content.ReadFromJsonAsync<RoundAuditResponse>();
        Assert.NotNull(repeatBody);
        Assert.Equal(firstBody.Id, repeatBody!.Id);

        var listResp = await _client.GetFromJsonAsync<List<RoundAuditResponse>>("/api/rounds?runId=run-idempotent-1");
        Assert.NotNull(listResp);
        Assert.Single(listResp!);
    }

    [Theory]
    [InlineData("""{"runId":"run-bad","roundNumber":1,"participatingClientIds":["h1"],"clientCount":1,"metrics":{"global_loss":0.2},"patientData":{"mrn":"123"}}""")]
    [InlineData("""{"runId":"run-bad","roundNumber":1,"participatingClientIds":["h1"],"clientCount":1,"metrics":{"global_loss":0.2},"weights":[0.1,0.2]}""")]
    [InlineData("""{"runId":"run-bad","roundNumber":1,"participatingClientIds":["h1"],"clientCount":1,"metrics":{"patient_age":45}}""")]
    [InlineData("""{"runId":"run-bad","roundNumber":1,"participatingClientIds":["h1"],"clientCount":1,"metrics":{"layer_weights_norm":1.2}}""")]
    [InlineData("""{"runId":"run-bad","roundNumber":0,"participatingClientIds":["h1"],"clientCount":1,"metrics":{"global_loss":0.2}}""")]
    [InlineData("""{"runId":"run-bad","roundNumber":1,"participatingClientIds":["h1","h2"],"clientCount":1,"metrics":{"global_loss":0.2}}""")]
    public async Task PostRound_RejectsInvalidPatientOrWeightPayloads(string rawJson)
    {
        using var req = new HttpRequestMessage(HttpMethod.Post, "/api/rounds")
        {
            Content = new StringContent(rawJson, Encoding.UTF8, "application/json")
        };
        req.Headers.Add("X-Api-Key", AuditApiFactory.TestApiKey);

        var response = await _client.SendAsync(req);
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    private static HttpRequestMessage CreateAuthedPost(object payload)
    {
        var req = new HttpRequestMessage(HttpMethod.Post, "/api/rounds")
        {
            Content = JsonContent.Create(payload)
        };
        req.Headers.Add("X-Api-Key", AuditApiFactory.TestApiKey);
        return req;
    }
}
