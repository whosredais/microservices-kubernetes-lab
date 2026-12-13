package com.example.product;
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
@RestController
public class ProductController {
    public record Product(long id,String name,BigDecimal price) {}
    @GetMapping("/products") public List<Product> products() {
        return List.of(new Product(101,"Clavier",new BigDecimal("49.90")),new Product(102,"Ecran",new BigDecimal("199.90")));
    }
    @GetMapping("/products/{id}") public Product product(@PathVariable long id) {
        return products().stream().filter(p->p.id()==id).findFirst().orElseThrow(()->new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
    @GetMapping({"/","/meta"}) public Map<String,String> meta() {
        return Map.of("service","product-service","version","1.0","instance",System.getenv().getOrDefault("HOSTNAME","local"));
    }
    @GetMapping("/health") public Map<String,String> health() { return Map.of("status","UP"); }
}
