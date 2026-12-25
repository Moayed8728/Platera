package com.platera.administration.report;

import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Platform-wide order counts from Marketplace's order records. Read-only; no amounts and no personal data. */
@Service
public class AdminStatisticsService {
    /**
     * Contract schema Statistics, counted as {@code getMerchantStatistics} counts one store: {@code ordersPlaced} is
     * every order ever placed, including those cancelled later.
     */
    public record Statistics(long ordersPlaced, long ordersCollected) {}

    private final JdbcClient jdbc;

    public AdminStatisticsService(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(readOnly = true)
    public Statistics statistics() {
        return jdbc.sql("""
                        SELECT count(*) AS placed, count(*) FILTER (WHERE status = 'COLLECTED') AS collected
                        FROM marketplace_order
                        """)
                .query((row, index) -> new Statistics(row.getLong("placed"), row.getLong("collected"))).single();
    }
}
