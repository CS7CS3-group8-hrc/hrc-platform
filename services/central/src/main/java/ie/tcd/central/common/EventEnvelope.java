package ie.tcd.central.common;

import java.time.Instant;
import java.util.Map;
import java.util.UUID;

/** Same fields as the Python agents' Event: eventId, correlationId, hospitalId, type, ts, payload. */
public record EventEnvelope(String eventId, String correlationId, String hospitalId,
                            String type, String ts, Map<String, Object> payload) {

    public static EventEnvelope of(String type, String hospitalId, String correlationId, Map<String, Object> payload) {
        return new EventEnvelope(UUID.randomUUID().toString(), correlationId, hospitalId,
                type, Instant.now().toString(), payload);
    }
}