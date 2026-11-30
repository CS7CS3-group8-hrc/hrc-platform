package ie.tcd.central.ping;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "ping_log")
public class PingLog {

    @Id @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private String correlationId;
    private String hospitalId;
    private String target;
    private String requestText;
    private String status;
    private String replyMessage;
    private Instant createdAt;
    private Instant repliedAt;

    protected PingLog() {}                       // for JPA

    public static PingLog sent(String correlationId, PingRequest req) {
        PingLog log = new PingLog();
        log.correlationId = correlationId;
        log.hospitalId = req.hospitalId();
        log.target = req.target();
        log.requestText = req.text();
        log.status = "SENT";
        log.createdAt = Instant.now();
        return log;
    }

    public void reply(String status, String message) {
        this.status = status;
        this.replyMessage = message;
        this.repliedAt = Instant.now();
    }

    public Long getId() { return id; }
    public String getCorrelationId() { return correlationId; }
    public String getHospitalId() { return hospitalId; }
    public String getTarget() { return target; }
    public String getRequestText() { return requestText; }
    public String getStatus() { return status; }
    public String getReplyMessage() { return replyMessage; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getRepliedAt() { return repliedAt; }
}