package com.example.user;

import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class UserController {
    private static final Logger LOG=LoggerFactory.getLogger(UserController.class);
    private final String version, productUrl, orderUrl;
    private final boolean fail;
    private final RestClient product, order;
    public record User(long id,String name,String loyaltyTier) {}

    public UserController(@Value("${app.version}") String version,@Value("${lab.fail-users}") boolean fail,
            @Value("${product.service.url}") String productUrl,@Value("${order.service.url}") String orderUrl) {
        this.version=version; this.fail=fail; this.productUrl=productUrl; this.orderUrl=orderUrl;
        var factory=new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofSeconds(2)); factory.setReadTimeout(Duration.ofSeconds(3));
        product=RestClient.builder().requestFactory(factory).baseUrl(productUrl).build();
        order=RestClient.builder().requestFactory(factory).baseUrl(orderUrl).build();
    }
    private List<User> data() { return List.of(new User(1,"Alice",version.equals("1.1")?"gold":"standard"),new User(2,"Bob","standard")); }
    @GetMapping({"/","/meta"}) public Map<String,String> meta() {
        return Map.of("service","user-service","version",version,"instance",System.getenv().getOrDefault("HOSTNAME","local"));
    }
    @GetMapping("/health") public Map<String,String> health() { return Map.of("status","UP"); }
    @GetMapping("/users") public ResponseEntity<?> users() {
        if(fail) return ResponseEntity.status(500).body(Map.of("error","Internal Server Error","simulation",true,"version",version));
        return ResponseEntity.ok().header("X-Service-Version",version).body(data());
    }
    @GetMapping("/users/{id}") public User user(@PathVariable long id) {
        return data().stream().filter(u->u.id()==id).findFirst().orElseThrow(()->new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
    @GetMapping("/users/{id}/overview") public Map<String,Object> overview(@PathVariable long id) {
        LOG.info("GET products via {}; GET orders via {}",productUrl,orderUrl);
        Object products=product.get().uri("/products").retrieve().body(List.class);
        Object orders=order.get().uri("/orders?userId={id}",id).retrieve().body(List.class);
        return Map.of("user",user(id),"products",products,"orders",orders,
                      "upstreamUrls",Map.of("product",productUrl,"order",orderUrl));
    }
    @ExceptionHandler(RestClientException.class) public ResponseEntity<?> upstreamFailure(RestClientException e) {
        LOG.warn("Un service distant est indisponible: {}",e.getClass().getSimpleName());
        return ResponseEntity.status(503).body(Map.of("error","Upstream unavailable"));
    }
}
