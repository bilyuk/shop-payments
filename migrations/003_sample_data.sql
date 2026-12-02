INSERT INTO carts (id, user_id, status) VALUES
    ('c2c2c2c2-c2c2-c2c2-c2c2-c2c2c2c2c2c2',
     '22222222-2222-2222-2222-222222222222',
     'active');

INSERT INTO cart_items (cart_id, product_id, quantity, unit_price) VALUES
    ('c2c2c2c2-c2c2-c2c2-c2c2-c2c2c2c2c2c2',
     'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', 1, 89.99);

INSERT INTO user_payment_methods (id, user_id, provider_token, last_four, is_default) VALUES
    ('22222222-3333-4444-5555-666666666666',
     '22222222-2222-2222-2222-222222222222',
     'tok_fail_bob_visa', '0002', TRUE);
