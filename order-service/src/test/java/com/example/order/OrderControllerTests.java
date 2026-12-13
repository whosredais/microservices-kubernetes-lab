package com.example.order;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class OrderControllerTests {
    private OrderController controller() { return new OrderController("http://localhost:8081","http://localhost:8082"); }
    @Test void listsTwoOrders() { assertEquals(2,controller().orders(null).size()); }
    @Test void filtersByUserAndKeepsProductReference() { var orders=controller().orders(1L); assertEquals(1,orders.size()); assertEquals(101,orders.get(0).productId()); }
}
