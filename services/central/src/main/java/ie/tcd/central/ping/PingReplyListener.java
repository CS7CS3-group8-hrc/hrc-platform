package ie.tcd.central.ping;

import ie.tcd.central.common.EventEnvelope;
import ie.tcd.central.common.Topics;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

@Component
class PingReplyListener {

    private final PingService service;
    private final JsonMapper json;

    PingReplyListener(PingService service, JsonMapper json) {
        this.service = service;
        this.json = json;
    }

    @KafkaListener(topics = Topics.PING_REPLIES)
    void onMessage(String message) {
        service.onReply(json.readValue(message, EventEnvelope.class));
    }
}