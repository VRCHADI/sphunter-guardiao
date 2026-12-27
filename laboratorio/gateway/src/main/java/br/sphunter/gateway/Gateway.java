package br.sphunter.gateway;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Map;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.gateway.route.RouteLocator;
import org.springframework.cloud.gateway.route.builder.RouteLocatorBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtIssuerValidator;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;
import org.springframework.security.oauth2.jwt.NimbusReactiveJwtDecoder;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;
import org.springframework.security.converter.RsaKeyConverters;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
public class Gateway {
    static final String ISSUER = "urn:sphunter:guardiao:issuer";
    static final String AUDIENCE = "urn:sphunter:guardiao:gateway";
    static final String ENROLL = "/api/passkey/ativar/**";
    static final String[] ACCESS = {
        "/api/cadastro", "/api/login", "/api/passkey/entrar/opcoes", "/api/passkey/entrar/confirmar"
    };

    public static void main(String[] args) {
        SpringApplication.run(Gateway.class, args);
    }

    @Bean
    RouteLocator rotas(RouteLocatorBuilder builder) {
        return builder.routes()
            .route("emissor", route -> route
                .method(HttpMethod.POST).and()
                .path("/api/cadastro", "/api/login", "/api/passkey/ativar/opcoes",
                    "/api/passkey/ativar/confirmar", "/api/passkey/entrar/opcoes",
                    "/api/passkey/entrar/confirmar")
                .uri("lb://guardiao-emissor"))
            .route("missao", route -> route.method(HttpMethod.GET).and().path("/api/missao")
                .filters(filtros -> filtros.setPath("/interno/missao"))
                .uri("http://recurso:5001"))
            .build();
    }

    @Bean
    SecurityWebFilterChain seguranca(ServerHttpSecurity http) {
        return http.csrf(ServerHttpSecurity.CsrfSpec::disable)
            .requestCache(ServerHttpSecurity.RequestCacheSpec::disable)
            .securityContextRepository(NoOpServerSecurityContextRepository.getInstance())
            .headers(headers -> headers.contentSecurityPolicy(csp -> csp.policyDirectives(
                "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                    + "base-uri 'none'; frame-ancestors 'none'; form-action 'self'")))
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/", "/index.html", "/app.js", "/style.css").permitAll()
                .pathMatchers(HttpMethod.POST, ACCESS).permitAll()
                .pathMatchers(HttpMethod.POST, ENROLL).hasAuthority("SCOPE_enroll")
                .pathMatchers(HttpMethod.GET, "/api/sessao").hasAuthority("SCOPE_session")
                .pathMatchers(HttpMethod.GET, "/api/missao").hasAuthority("SCOPE_operacao")
                .anyExchange().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt(jwt -> {}))
            .build();
    }

    @Bean
    ReactiveJwtDecoder decodificador() throws IOException {
        try (var arquivo = Files.newInputStream(Path.of("/run/guardiao/public/assinatura.pem"))) {
            var chave = RsaKeyConverters.x509().convert(arquivo);
            var decoder = NimbusReactiveJwtDecoder.withPublicKey(chave)
                .signatureAlgorithm(SignatureAlgorithm.RS256).build();
            decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
                new JwtTimestampValidator(Duration.ZERO), new JwtIssuerValidator(ISSUER),
                jwt -> jwt.getExpiresAt() != null && jwt.getSubject() != null
                    && jwt.getAudience() != null && jwt.getAudience().contains(AUDIENCE)
                    && ("passkey".equals(jwt.getClaimAsString("metodo"))
                        || "senha".equals(jwt.getClaimAsString("metodo")))
                    ? OAuth2TokenValidatorResult.success()
                    : OAuth2TokenValidatorResult.failure(
                        new OAuth2Error("invalid_token", "Claims obrigatórios inválidos", null))));
            return decoder;
        }
    }

    @GetMapping("/api/sessao")
    Map<String, String> sessao(@AuthenticationPrincipal Jwt token) {
        return Map.of("conta", token.getSubject(), "metodo", token.getClaimAsString("metodo"));
    }
}
