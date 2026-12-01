package ie.tcd.central.ping;

import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PingLogRepository extends JpaRepository<PingLog, Long> {
    Optional<PingLog> findByCorrelationId(String correlationId);
    List<PingLog> findTop20ByOrderByCreatedAtDesc();
}