package com.platera.merchant.operations;

import com.platera.administration.auth.AuthenticatedUser;
import com.platera.merchant.MerchantCatalog.Unit;
import com.platera.merchant.domain.ProductDetails;
import com.platera.merchant.operations.MerchantCatalogDtos.MerchantProduct;
import com.platera.merchant.operations.MerchantCatalogDtos.Page;
import com.platera.merchant.operations.MerchantCatalogDtos.ProductChange;
import com.platera.merchant.operations.MerchantCatalogDtos.ProductInput;
import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Merchant-owned products ({@code listOwnedProducts}, {@code createProduct}, {@code getOwnedProduct},
 * {@code updateProduct}). The owner comes from the authenticated principal (V9 {@code product.merchant_id}); shared
 * catalog products are never claimed or edited here.
 *
 * <p>Ingredient identity is a reference to an existing canonical ingredient, or null for unknown: it is never inferred
 * from the name. Dietary and allergen evidence stay UNKNOWN until verified evidence exists. Name, package and
 * ingredient are locked once any listing uses the product, so a listed identity cannot change without moderation;
 * the merchant creates a new product instead.
 */
@Service
public class MerchantProductService {
    public record IngredientOption(UUID id, String name) {}

    @Transactional(readOnly = true)
    public Page<IngredientOption> ingredients(int page, int size) {
        var count = jdbc.sql("SELECT count(*) FROM ingredient").query(Long.class).single();
        var items = jdbc.sql("""
                SELECT id, canonical_name FROM ingredient
                ORDER BY canonical_name, id LIMIT :size OFFSET :offset
                """).param("size", size).param("offset", (long) page * size)
                .query((row, index) -> new IngredientOption(row.getObject("id", UUID.class),
                        row.getString("canonical_name"))).list();
        return new Page<>(items, page, size, count);
    }

    private static final String SELECT = """
            SELECT p.id, p.name, p.description, p.category, p.ingredient_id, p.package_quantity, p.package_unit,
                   p.active, EXISTS (SELECT 1 FROM listing l WHERE l.product_id = p.id) AS listed
            FROM product p
            """;

    private final JdbcClient jdbc;
    private final OwnedStoreLocks locks;

    public MerchantProductService(JdbcClient jdbc, OwnedStoreLocks locks) {
        this.jdbc = jdbc;
        this.locks = locks;
    }

    @Transactional(readOnly = true)
    public Page<MerchantProduct> list(AuthenticatedUser merchant, int page, int size) {
        long total = jdbc.sql("SELECT count(*) FROM product WHERE merchant_id = :merchant")
                .param("merchant", merchant.id()).query(Long.class).single();
        var items = jdbc.sql(SELECT + " WHERE p.merchant_id = :merchant ORDER BY lower(p.name), p.id"
                        + " LIMIT :limit OFFSET :offset")
                .param("merchant", merchant.id()).param("limit", size).param("offset", (long) page * size)
                .query(MerchantProductService::map).list();
        return new Page<>(items, page, size, total);
    }

    @Transactional(readOnly = true)
    public MerchantProduct get(AuthenticatedUser merchant, UUID productId) {
        return jdbc.sql(SELECT + " WHERE p.id = :id AND p.merchant_id = :merchant")
                .param("id", productId).param("merchant", merchant.id())
                .query(MerchantProductService::map).optional().orElseThrow(MerchantProblem::productNotFound);
    }

    @Transactional
    public MerchantProduct create(AuthenticatedUser merchant, ProductInput input) {
        locks.lockCapableMerchant(merchant);
        var details = details(input.name(), input.description(), input.category(), input.packageQuantity(),
                input.packageUnit());
        requireKnownIngredient(input.ingredientId());
        UUID id = UUID.randomUUID();
        jdbc.sql("""
                INSERT INTO product (id, ingredient_id, name, description, category, package_quantity, package_unit,
                                     active, merchant_id)
                VALUES (:id, :ingredient, :name, :description, :category, :quantity, :unit, true, :merchant)
                """)
                .param("id", id).param("ingredient", input.ingredientId()).param("name", details.name())
                .param("description", details.description()).param("category", details.category())
                .param("quantity", details.packageQuantity()).param("unit", details.packageUnit().name())
                .param("merchant", merchant.id())
                .update();
        return get(merchant, id);
    }

    @Transactional
    public MerchantProduct update(AuthenticatedUser merchant, UUID productId, ProductChange change) {
        locks.lockCapableMerchant(merchant);
        var current = jdbc.sql(SELECT + " WHERE p.id = :id AND p.merchant_id = :merchant FOR UPDATE OF p")
                .param("id", productId).param("merchant", merchant.id())
                .query(MerchantProductService::map).optional().orElseThrow(MerchantProblem::productNotFound);
        var details = details(change.name(), change.description(), change.category(), change.packageQuantity(),
                change.packageUnit());
        requireKnownIngredient(change.ingredientId());
        boolean identityChanged = !current.name().equals(details.name())
                || new BigDecimal(current.packageQuantity()).compareTo(details.packageQuantity()) != 0
                || current.packageUnit() != details.packageUnit()
                || !Objects.equals(current.ingredientId(), change.ingredientId());
        if (identityChanged && current.listed()) {
            throw MerchantProblem.conflict("PRODUCT_IN_USE",
                    "A listed product's name, package and ingredient cannot change. Create a new product instead.");
        }
        jdbc.sql("""
                UPDATE product SET ingredient_id = :ingredient, name = :name, description = :description,
                       category = :category, package_quantity = :quantity, package_unit = :unit, active = :active
                WHERE id = :id
                """)
                .param("ingredient", change.ingredientId()).param("name", details.name())
                .param("description", details.description()).param("category", details.category())
                .param("quantity", details.packageQuantity()).param("unit", details.packageUnit().name())
                .param("active", change.active()).param("id", productId)
                .update();
        return get(merchant, productId);
    }

    private void requireKnownIngredient(UUID ingredientId) {
        if (ingredientId == null) {
            return;
        }
        boolean known = jdbc.sql("SELECT 1 FROM ingredient WHERE id = :id").param("id", ingredientId)
                .query(Integer.class).optional().isPresent();
        if (!known) {
            throw MerchantProblem.invalid("UNKNOWN_INGREDIENT", "The ingredient is not in the canonical catalog.");
        }
    }

    private static ProductDetails details(String name, String description, String category, String quantity,
                                          Unit unit) {
        try {
            return new ProductDetails(name, description, category, new BigDecimal(quantity), unit);
        } catch (IllegalArgumentException invalid) {
            throw MerchantProblem.invalid("INVALID_PRODUCT", invalid.getMessage() + ".");
        }
    }

    private static MerchantProduct map(ResultSet row, int index) throws SQLException {
        return new MerchantProduct(row.getObject("id", UUID.class), row.getString("name"),
                row.getString("description"), row.getString("category"),
                row.getObject("ingredient_id", UUID.class),
                row.getBigDecimal("package_quantity").stripTrailingZeros().toPlainString(),
                Unit.valueOf(row.getString("package_unit")), row.getBoolean("active"), row.getBoolean("listed"),
                ProductDetails.SafetyEvidence.UNKNOWN, ProductDetails.SafetyEvidence.UNKNOWN);
    }
}
