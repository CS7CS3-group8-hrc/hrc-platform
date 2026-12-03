package ie.tcd.central.ping;

public record PingResponse(String correlationId, String status, String agent, String message) {}