-- Original synthetic knowledge. Approval here is culinary and specific to the fixture.
INSERT INTO ingredient (id, canonical_name) VALUES
    ('30000000-0000-4000-8000-000000000003', 'cauliflower')
ON CONFLICT DO NOTHING;

INSERT INTO ingredient_alias (alias, ingredient_id) VALUES
    ('chicken fillet', '30000000-0000-4000-8000-000000000001'),
    ('broccoli florets', '30000000-0000-4000-8000-000000000002'),
    ('cauliflower florets', '30000000-0000-4000-8000-000000000003')
ON CONFLICT DO NOTHING;

INSERT INTO ingredient_substitution (ingredient_id, replacement_id, unit, ratio, condition, rationale) VALUES
    ('30000000-0000-4000-8000-000000000002', '30000000-0000-4000-8000-000000000003',
     'G', 1.0000, 'Use only for the synthetic chicken and broccoli skillet with user approval.',
     'An equal mass of cauliflower florets is an optional texture variation for this example dish.')
ON CONFLICT DO NOTHING;
