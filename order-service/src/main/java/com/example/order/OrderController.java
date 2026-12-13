package com.example.order;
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
public class OrderController {
    private static final Logger LOG=LoggerFactory.getLogger(OrderController.class);
    private final String userUrl, productUrl;
    private final RestClient user,product;
    public record Order(long id,long userId,long productId,int quantity) {}
    public OrderController(@Value("${user.service.url}") String userUrl,@Value("${product.service.url}") String productUrl) {
        this.userUrl=userUrl; this.productUrl=productUrl;
        var factory=new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofSeconds(2)); factory.setReadTimeout(Duration.ofSeconds(3));
        user=RestClient.builder().requestFactory(factory).baseUrl(userUrl).build();
        product=RestClient.builder().requestFactory(factory).baseUrl(productUrl).build();
    }
    @GetMapping("/orders") public List<Order> orders(@RequestParam(required=false) Long userId) {
        return List.of(new Order(1001,1,101,2),new Order(1002,2,102,1)).stream().filter(o->userId==null||o.userId()==userId).toList();
    }
    @GetMapping("/orders/{id}/details") public Map<String,Object> details(@PathVariable long id) {
        Order order=orders(null).stream().filter(o->o.id()==id).findFirst().orElseThrow(()->new ResponseStatusException(HttpStatus.NOT_FOUND));
        LOG.info("GET user via {}; GET product via {}",userUrl,productUrl);
        return Map.of("order",order,"user",user.get().uri("/users/{id}",order.userId()).retrieve().body(Map.class),
            "product",product.get().uri("/products/{id}",order.productId()).retrieve().body(Map.class),
            "upstreamUrls",Map.of("user",userUrl,"product",productUrl));
    }
    @GetMapping({"/","/meta"}) public Map<String,String> meta() {
        return Map.of("service","order-service","version","1.0","instance",System.getenv().getOrDefault("HOSTNAME","local"));
    }
    @GetMapping("/health") public Map<String,String> health() { return Map.of("status","UP"); }
    @ExceptionHandler(RestClientException.class) public ResponseEntity<?> upstreamFailure(RestClientException e) {
        LOG.warn("Un service distant est indisponible: {}",e.getClass().getSimpleName());
        return ResponseEntity.status(503).body(Map.of("error","Upstream unavailable"));
    }
}
