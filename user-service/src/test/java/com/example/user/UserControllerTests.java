package com.example.user;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class UserControllerTests {
    private UserController controller(String version,boolean broken) { return new UserController(version,broken,"http://localhost:8082","http://localhost:8083"); }
    @Test void baselineUsersAndVersion() {
        var response=controller("1.0",false).users(); assertEquals(200,response.getStatusCode().value());
        var users=(List<?>)response.getBody(); assertEquals(2,users.size());
        assertEquals("standard",((UserController.User)users.get(0)).loyaltyTier());
    }
    @Test void upgradedUserHasGoldTier() { assertEquals("gold",controller("1.1",false).user(1).loyaltyTier()); }
    @Test void deliberateBugReturns500() { assertEquals(500,controller("1.1",true).users().getStatusCode().value()); }
}
