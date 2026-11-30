package ie.tcd.central.ping;

import jakarta.validation.constraints.NotBlank;

public record PingRequest(@NotBlank String target, @NotBlank String hospitalId, @NotBlank String text) {}