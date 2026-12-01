package ie.tcd.central.config;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

class SecurityConfigTest {

    private static Jwt.Builder token() {
        return Jwt.withTokenValue("t")
                .header("alg", "RS256")
                .subject("user-1")
                .claim("preferred_username", "commander")
                .issuedAt(Instant.now())
                .expiresAt(Instant.now().plusSeconds(300));
    }

    private static List<String> authorities(Jwt jwt) {
        return SecurityConfig.rolesFrom(jwt).stream().map(GrantedAuthority::getAuthority).toList();
    }

    @Test
    void mapsRolesClaimToRoleAuthorities() {
        Jwt jwt = token().claim("roles", List.of("incident_commander", "bed_manager")).build();
        assertThat(authorities(jwt)).containsExactly("ROLE_incident_commander", "ROLE_bed_manager");
    }

    @Test
    void fallsBackToKeycloakRealmAccess() {
        Jwt jwt = token().claim("realm_access", Map.of("roles", List.of("icu_consultant"))).build();
        assertThat(authorities(jwt)).containsExactly("ROLE_icu_consultant");
    }

    @Test
    void noRolesMeansNoAuthorities() {
        assertThat(authorities(token().build())).isEmpty();
    }

    @Test
    void principalIsTheUsername() {
        Jwt jwt = token().claim("roles", List.of("bed_manager")).build();
        assertThat(SecurityConfig.keycloakJwtConverter().convert(jwt).getName()).isEqualTo("commander");
    }
}
