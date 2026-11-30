package ie.tcd.central.ping;

import jakarta.validation.Valid;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/ping")
class PingController {

    private final PingService service;
    private final PingLogRepository repository;

    PingController(PingService service, PingLogRepository repository) {
        this.service = service;
        this.repository = repository;
    }

    @PostMapping
    ResponseEntity<PingResponse> ping(@Valid @RequestBody PingRequest request) {
        PingResponse response = service.ping(request);
        HttpStatus status = "PingSaved".equals(response.status()) ? HttpStatus.OK : HttpStatus.GATEWAY_TIMEOUT;
        return ResponseEntity.status(status).body(response);
    }

    @GetMapping
    List<PingLog> recent() {                     // last 20 pings, for the UI or a quick check
        return repository.findTop20ByOrderByCreatedAtDesc();
    }
}