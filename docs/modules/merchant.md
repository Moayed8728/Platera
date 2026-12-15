# Merchant and inventory

Moayed Mohamed is acting owner until further notice. Garrah Thabit is the original owner. Merchant owns merchant stores, listing prices and expiry, inventory, pickup slots, incoming orders, fulfillment and merchant statistics. Start with [MER-001](../tasks/README.md#merchant). Expose an available-listing projection and keep stock mutation local to the merchant service. Fulfillment updates Marketplace's order and both modules verify the merchant owns the store.
