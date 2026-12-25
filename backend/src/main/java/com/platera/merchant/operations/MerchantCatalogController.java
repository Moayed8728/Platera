package com.platera.merchant.operations;

import com.platera.administration.auth.AuthenticatedUser;
import com.platera.merchant.operations.MerchantCatalogDtos.MerchantProduct;
import com.platera.merchant.operations.MerchantCatalogDtos.MerchantStore;
import com.platera.merchant.operations.MerchantCatalogDtos.Page;
import com.platera.merchant.operations.MerchantCatalogDtos.ProductChange;
import com.platera.merchant.operations.MerchantCatalogDtos.ProductInput;
import com.platera.merchant.operations.MerchantCatalogDtos.StoreInput;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/** The merchant's own stores and products. Approved merchants only, through {@code /api/v1/merchant/**}. */
@RestController
@RequestMapping("/api/v1/merchant")
public class MerchantCatalogController {
    private final MerchantStoreService stores;
    private final MerchantProductService products;

    public MerchantCatalogController(MerchantStoreService stores, MerchantProductService products) {
        this.stores = stores;
        this.products = products;
    }

    @GetMapping("/stores")
    Page<MerchantStore> listOwnedStores(@RequestParam(defaultValue = "0") @Min(0) int page,
                                        @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size,
                                        @AuthenticationPrincipal AuthenticatedUser merchant) {
        return stores.list(merchant, page, size);
    }

    @PostMapping("/stores")
    @ResponseStatus(HttpStatus.CREATED)
    MerchantStore createStore(@Valid @RequestBody StoreInput input,
                              @AuthenticationPrincipal AuthenticatedUser merchant) {
        return stores.create(merchant, input);
    }

    @GetMapping("/ingredients")
    Page<MerchantProductService.IngredientOption> ingredients(
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size) {
        return products.ingredients(page, size);
    }

    @GetMapping("/products")
    Page<MerchantProduct> listOwnedProducts(@RequestParam(defaultValue = "0") @Min(0) int page,
                                            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size,
                                            @AuthenticationPrincipal AuthenticatedUser merchant) {
        return products.list(merchant, page, size);
    }

    @PostMapping("/products")
    @ResponseStatus(HttpStatus.CREATED)
    MerchantProduct createProduct(@Valid @RequestBody ProductInput input,
                                  @AuthenticationPrincipal AuthenticatedUser merchant) {
        return products.create(merchant, input);
    }

    @GetMapping("/products/{productId}")
    MerchantProduct getOwnedProduct(@PathVariable UUID productId,
                                    @AuthenticationPrincipal AuthenticatedUser merchant) {
        return products.get(merchant, productId);
    }

    @PatchMapping("/products/{productId}")
    MerchantProduct updateProduct(@PathVariable UUID productId, @Valid @RequestBody ProductChange change,
                                  @AuthenticationPrincipal AuthenticatedUser merchant) {
        return products.update(merchant, productId, change);
    }
}
