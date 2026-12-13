package com.example.product;
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;
class ProductControllerTests {
    @Test void catalogContainsTwoProducts() { assertEquals(2,new ProductController().products().size()); }
    @Test void productHasExpectedPrice() { assertEquals(new BigDecimal("49.90"),new ProductController().product(101).price()); }
    @Test void missingProductReturns404() { assertEquals(404,assertThrows(ResponseStatusException.class,()->new ProductController().product(999)).getStatusCode().value()); }
}
