package ie.tcd.central.ping;

import ie.tcd.central.common.EventEnvelope;
import ie.tcd.central.common.Topics;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.*;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;
import tools.jackson.databind.json.JsonMapper;

@Service
public class PingService {

    private static final Logger log = LoggerFactory.getLogger(PingService.class);
    private static final long TIMEOUT_SECONDS = 5;

    private final KafkaTemplate<String, String> kafka;
    private final JsonMapper json;
    private final PingLogRepository repository;
    private final Map<String, CompletableFuture<EventEnvelope>> pending = new ConcurrentHashMap<>();

    public PingService(KafkaTemplate<String, String> kafka, JsonMapper json, PingLogRepository repository) {
        this.kafka = kafka;
        this.json = json;
        this.repository = repository;
    }

    public PingResponse ping(PingRequest req) {
        String correlationId = UUID.randomUUID().toString();
        repository.save(PingLog.sent(correlationId, req));

        CompletableFuture<EventEnvelope> reply = new CompletableFuture<>();
        pending.put(correlationId, reply);

        EventEnvelope event = EventEnvelope.of("PingRequested", req.hospitalId(), correlationId,
                Map.of("target", req.target(), "text", req.text()));
        kafka.send(Topics.PING_REQUESTS, req.hospitalId(), json.writeValueAsString(event));
        log.info("Ping {} sent to {} at {}", correlationId, req.target(), req.hospitalId());

        try {
            EventEnvelope r = reply.get(TIMEOUT_SECONDS, TimeUnit.SECONDS);
            return new PingResponse(correlationId, r.type(),
                    String.valueOf(r.payload().get("agent")), String.valueOf(r.payload().get("message")));
        } catch (TimeoutException e) {
            saveReply(correlationId, "TIMEOUT", "No reply within " + TIMEOUT_SECONDS + "s");
            return new PingResponse(correlationId, "TIMEOUT", req.target(), null);
        } catch (InterruptedException | ExecutionException e) {
            Thread.currentThread().interrupt();
            return new PingResponse(correlationId, "ERROR", req.target(), e.getMessage());
        } finally {
            pending.remove(correlationId);
        }
    }

    /** Called by the Kafka listener for every reply. */
    public void onReply(EventEnvelope reply) {
        saveReply(reply.correlationId(), reply.type(), String.valueOf(reply.payload().get("message")));
        CompletableFuture<EventEnvelope> waiting = pending.get(reply.correlationId());
        if (waiting != null) waiting.complete(reply);
        log.info("Ping {} reply: {} from {}", reply.correlationId(), reply.type(), reply.payload().get("agent"));
    }

    private void saveReply(String correlationId, String status, String message) {
        repository.findByCorrelationId(correlationId).ifPresent(p -> {
            p.reply(status, message);
            repository.save(p);
        });
    }
}