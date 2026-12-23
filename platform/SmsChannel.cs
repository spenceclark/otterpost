// The platform keeps destinations and provider credentials outside the case,
// service projections and user API responses.
public interface ISmsGateway
{
    string Mode { get; } // simulated, disabled (inbound only), live
    Guid CustomerId { get; }
    string EnrollmentId { get; }
    string MaskedContact { get; }
    int DailySegments { get; }
    Guid? ArmId { get; }
    Task<SmsSubmission> SubmitAsync(Guid notificationId, string body);
}

public record SmsSubmission(string Status, string? Sid = null);

public sealed partial class Desk
{
    public ISmsGateway Sms { get; init; } = new SimulatedMailbox();
}

public sealed class SimulatedMailbox : ISmsGateway
{
    public string Mode => "simulated";
    public Guid CustomerId => Guid.Empty;
    public string EnrollmentId => "simulated";
    public string MaskedContact => "•••• 1047";
    public int DailySegments => 0;
    public Guid? ArmId => null;
    public Task<SmsSubmission> SubmitAsync(Guid notificationId, string body) =>
        throw new InvalidOperationException("Simulated delivery uses the local mailbox.");
}
