-- =============================================================================
--  VEHICLE RENTAL SYSTEM — ADVANCED DBMS (ADBMS) PostgreSQL Script
--  Generated from EER Diagram: final_eer.drawio
-- =============================================================================
--  CONTENTS:
--    1.  EXTENSIONS & SETUP
--    2.  TABLE CREATION (with constraints)
--    3.  INDEXES
--    4.  VIEWS
--    5.  TEMPORAL TABLES (System-Versioned via history tables + triggers)
--    6.  STORED PROCEDURES
--    7.  FUNCTIONS
--    8.  TRIGGERS
--    9.  TRANSACTIONS (named, with savepoints)
--   10.  EXCEPTIONS / CUSTOM ERROR HANDLING
--   11.  CURSORS
--   12.  SAMPLE DATA
-- =============================================================================


-- =============================================================================
-- 1. EXTENSIONS & SETUP
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- for password hashing

-- Drop schema and recreate for clean slate (comment out in production)
-- DROP SCHEMA public CASCADE; CREATE SCHEMA public;

-- =============================================================================
-- 2. TABLE CREATION
-- =============================================================================

-- ---------------- ENUMS ----------------

CREATE TYPE user_role         AS ENUM ('customer', 'staff');
CREATE TYPE booking_status    AS ENUM ('pending', 'confirmed', 'cancelled', 'completed');
CREATE TYPE vehicle_status    AS ENUM ('available', 'rented', 'maintenance', 'retired');
CREATE TYPE damage_status     AS ENUM ('reported', 'under_review', 'repaired', 'written_off');
CREATE TYPE payment_method    AS ENUM ('cash', 'card', 'upi', 'bank_transfer', 'online');
CREATE TYPE loyalty_level     AS ENUM ('bronze', 'silver', 'gold', 'platinum');
CREATE TYPE transmission_type AS ENUM ('manual', 'automatic', 'semi-automatic');
CREATE TYPE vehicle_type      AS ENUM ('car', 'bus');

-- -----------------------------------------------------------------------
-- BRANCH
-- -----------------------------------------------------------------------
CREATE TABLE branch (
    branch_id     SERIAL        PRIMARY KEY,
    branch_name   VARCHAR(100)  NOT NULL UNIQUE,
    phone         VARCHAR(20),
    address       TEXT          NOT NULL,
    created_at    TIMESTAMP     NOT NULL DEFAULT NOW(),
    is_active     BOOLEAN       NOT NULL DEFAULT TRUE
);

-- -----------------------------------------------------------------------
-- LOCATION  (pickup / return points — may or may not be a branch)
-- -----------------------------------------------------------------------
CREATE TABLE location (
    location_id     SERIAL       PRIMARY KEY,
    name            VARCHAR(100) NOT NULL,
    address         TEXT         NOT NULL,
    contact_number  VARCHAR(20),
    branch_id       INT          REFERENCES branch(branch_id) ON DELETE SET NULL
);

-- -----------------------------------------------------------------------
-- USER (supertype)
-- -----------------------------------------------------------------------
CREATE TABLE users (
    user_id     SERIAL        PRIMARY KEY,
    first_name  VARCHAR(60)   NOT NULL,
    last_name   VARCHAR(60)   NOT NULL,
    email       VARCHAR(150)  NOT NULL UNIQUE,
    phone_no    VARCHAR(20)   NOT NULL,
    password    TEXT          NOT NULL,          -- stored as bcrypt hash
    role        user_role     NOT NULL,
    created_at  TIMESTAMP     NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMP     NOT NULL DEFAULT NOW()
);

-- -----------------------------------------------------------------------
-- CUSTOMER  (subtype of USER)
-- -----------------------------------------------------------------------
CREATE TABLE customer (
    user_id              INT           PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    driving_licence_no   VARCHAR(50)   NOT NULL UNIQUE,
    licence_expiry       DATE          NOT NULL,
    loyalty_level        loyalty_level NOT NULL DEFAULT 'bronze',
    CONSTRAINT chk_licence_not_expired CHECK (licence_expiry >= CURRENT_DATE)
);

-- -----------------------------------------------------------------------
-- STAFF  (subtype of USER)
-- -----------------------------------------------------------------------
CREATE TABLE staff (
    user_id      INT          PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    employee_no  VARCHAR(30)  NOT NULL UNIQUE,
    hire_date    DATE         NOT NULL DEFAULT CURRENT_DATE,
    job_title    VARCHAR(80)  NOT NULL,
    branch_id    INT          NOT NULL REFERENCES branch(branch_id) ON DELETE RESTRICT
);

-- -----------------------------------------------------------------------
-- VEHICLE  (supertype)
-- -----------------------------------------------------------------------
CREATE TABLE vehicle (
    vin          VARCHAR(17)    PRIMARY KEY,
    make         VARCHAR(60)    NOT NULL,
    model        VARCHAR(60)    NOT NULL,
    year         SMALLINT       NOT NULL CHECK (year BETWEEN 1980 AND EXTRACT(YEAR FROM NOW())::SMALLINT + 1),
    mileage      INT            NOT NULL DEFAULT 0 CHECK (mileage >= 0),
    daily_rate   NUMERIC(10,2)  NOT NULL CHECK (daily_rate > 0),
    status       vehicle_status NOT NULL DEFAULT 'available',
    vehicle_type vehicle_type   NOT NULL,
    branch_id    INT            NOT NULL REFERENCES branch(branch_id) ON DELETE RESTRICT,
    created_at   TIMESTAMP      NOT NULL DEFAULT NOW(),
    updated_at   TIMESTAMP      NOT NULL DEFAULT NOW()
);

-- -----------------------------------------------------------------------
-- CAR  (subtype of VEHICLE)
-- -----------------------------------------------------------------------
CREATE TABLE car (
    vin           VARCHAR(17)       PRIMARY KEY REFERENCES vehicle(vin) ON DELETE CASCADE,
    num_doors     SMALLINT          NOT NULL DEFAULT 4 CHECK (num_doors IN (2,3,4,5)),
    transmission  transmission_type NOT NULL DEFAULT 'manual'
);

-- -----------------------------------------------------------------------
-- BUS  (subtype of VEHICLE)
-- -----------------------------------------------------------------------
CREATE TABLE bus (
    vin              VARCHAR(17) PRIMARY KEY REFERENCES vehicle(vin) ON DELETE CASCADE,
    sitting_capacity SMALLINT    NOT NULL CHECK (sitting_capacity > 0),
    axle_count       SMALLINT    NOT NULL CHECK (axle_count >= 2)
);

-- -----------------------------------------------------------------------
-- BOOKING
-- -----------------------------------------------------------------------
CREATE TABLE booking (
    booking_no   SERIAL          PRIMARY KEY,
    customer_id  INT             NOT NULL REFERENCES customer(user_id) ON DELETE RESTRICT,
    staff_id     INT             REFERENCES staff(user_id) ON DELETE SET NULL,  -- managed by
    start_date   DATE            NOT NULL,
    end_date     DATE            NOT NULL,
    status       booking_status  NOT NULL DEFAULT 'pending',
    created_at   TIMESTAMP       NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_booking_dates CHECK (end_date > start_date)
);

-- -----------------------------------------------------------------------
-- RENTAL AGREEMENT
-- -----------------------------------------------------------------------
CREATE TABLE rental_agreement (
    agreement_no      SERIAL         PRIMARY KEY,
    booking_no        INT            NOT NULL REFERENCES booking(booking_no) ON DELETE RESTRICT,
    vin               VARCHAR(17)    NOT NULL REFERENCES vehicle(vin) ON DELETE RESTRICT,
    pickup_location   INT            NOT NULL REFERENCES location(location_id),
    return_location   INT            NOT NULL REFERENCES location(location_id),
    actual_start_date DATE,
    actual_return_date DATE,
    start_mileage     INT            NOT NULL DEFAULT 0,
    return_mileage    INT,
    total_cost        NUMERIC(12,2),
    created_at        TIMESTAMP      NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_return_mileage CHECK (return_mileage IS NULL OR return_mileage >= start_mileage),
    CONSTRAINT chk_actual_dates   CHECK (actual_return_date IS NULL OR actual_return_date >= actual_start_date)
);

-- -----------------------------------------------------------------------
-- PAYMENT
-- -----------------------------------------------------------------------
CREATE TABLE payment (
    payment_id       SERIAL          PRIMARY KEY,
    agreement_no     INT             NOT NULL REFERENCES rental_agreement(agreement_no) ON DELETE RESTRICT,
    amount           NUMERIC(12,2)   NOT NULL CHECK (amount > 0),
    method           payment_method  NOT NULL,
    payment_datetime TIMESTAMP       NOT NULL DEFAULT NOW(),
    notes            TEXT
);

-- -----------------------------------------------------------------------
-- MAINTENANCE LOG
-- -----------------------------------------------------------------------
CREATE TABLE maintenance_log (
    log_id       SERIAL         PRIMARY KEY,
    vin          VARCHAR(17)    NOT NULL REFERENCES vehicle(vin) ON DELETE CASCADE,
    service_date DATE           NOT NULL DEFAULT CURRENT_DATE,
    description  TEXT           NOT NULL,
    cost         NUMERIC(10,2)  NOT NULL CHECK (cost >= 0),
    performed_by INT            REFERENCES staff(user_id) ON DELETE SET NULL
);

-- -----------------------------------------------------------------------
-- DAMAGE REPORT
-- -----------------------------------------------------------------------
CREATE TABLE damage_report (
    report_id          SERIAL         PRIMARY KEY,
    vin                VARCHAR(17)    NOT NULL REFERENCES vehicle(vin) ON DELETE CASCADE,
    agreement_no       INT            REFERENCES rental_agreement(agreement_no) ON DELETE SET NULL,
    report_date        DATE           NOT NULL DEFAULT CURRENT_DATE,
    description        TEXT           NOT NULL,
    location_on_vehicle VARCHAR(100),
    estimated_cost     NUMERIC(10,2)  CHECK (estimated_cost >= 0),
    photo_url          TEXT,
    status             damage_status  NOT NULL DEFAULT 'reported',
    reported_by        INT            REFERENCES staff(user_id) ON DELETE SET NULL
);


-- =============================================================================
-- 3. INDEXES
-- =============================================================================

CREATE INDEX idx_users_email        ON users(email);
CREATE INDEX idx_users_role         ON users(role);
CREATE INDEX idx_customer_licence   ON customer(driving_licence_no);
CREATE INDEX idx_staff_branch       ON staff(branch_id);
CREATE INDEX idx_vehicle_status     ON vehicle(status);
CREATE INDEX idx_vehicle_branch     ON vehicle(branch_id);
CREATE INDEX idx_vehicle_type       ON vehicle(vehicle_type);
CREATE INDEX idx_booking_customer   ON booking(customer_id);
CREATE INDEX idx_booking_dates      ON booking(start_date, end_date);
CREATE INDEX idx_booking_status     ON booking(status);
CREATE INDEX idx_rental_vin         ON rental_agreement(vin);
CREATE INDEX idx_rental_booking     ON rental_agreement(booking_no);
CREATE INDEX idx_payment_agreement  ON payment(agreement_no);
CREATE INDEX idx_maintenance_vin    ON maintenance_log(vin);
CREATE INDEX idx_maintenance_date   ON maintenance_log(service_date);
CREATE INDEX idx_damage_vin         ON damage_report(vin);
CREATE INDEX idx_damage_status      ON damage_report(status);


-- =============================================================================
-- 4. VIEWS
-- =============================================================================

-- Active bookings with customer & vehicle details
CREATE OR REPLACE VIEW vw_active_bookings AS
SELECT
    b.booking_no,
    u.first_name || ' ' || u.last_name AS customer_name,
    u.email,
    c.driving_licence_no,
    b.start_date,
    b.end_date,
    b.status,
    v.vin,
    v.make,
    v.model,
    v.year,
    v.daily_rate,
    br.branch_name
FROM booking b
JOIN customer c  ON c.user_id    = b.customer_id
JOIN users    u  ON u.user_id    = c.user_id
JOIN rental_agreement ra ON ra.booking_no = b.booking_no
JOIN vehicle  v  ON v.vin        = ra.vin
JOIN branch   br ON br.branch_id = v.branch_id
WHERE b.status IN ('pending', 'confirmed');

-- Revenue summary by branch
CREATE OR REPLACE VIEW vw_revenue_by_branch AS
SELECT
    br.branch_name,
    COUNT(DISTINCT ra.agreement_no) AS total_rentals,
    COALESCE(SUM(p.amount), 0)      AS total_revenue
FROM branch br
LEFT JOIN vehicle v   ON v.branch_id    = br.branch_id
LEFT JOIN rental_agreement ra ON ra.vin = v.vin
LEFT JOIN payment p   ON p.agreement_no = ra.agreement_no
GROUP BY br.branch_id, br.branch_name
ORDER BY total_revenue DESC;

-- Fleet availability summary
CREATE OR REPLACE VIEW vw_fleet_summary AS
SELECT
    br.branch_name,
    v.vehicle_type,
    COUNT(*) FILTER (WHERE v.status = 'available')   AS available,
    COUNT(*) FILTER (WHERE v.status = 'rented')      AS rented,
    COUNT(*) FILTER (WHERE v.status = 'maintenance') AS in_maintenance,
    COUNT(*) AS total
FROM vehicle v
JOIN branch br ON br.branch_id = v.branch_id
GROUP BY br.branch_id, br.branch_name, v.vehicle_type;

-- Customer loyalty view
CREATE OR REPLACE VIEW vw_customer_loyalty AS
SELECT
    u.user_id,
    u.first_name || ' ' || u.last_name AS full_name,
    c.loyalty_level,
    COUNT(b.booking_no)                 AS total_bookings,
    COALESCE(SUM(ra.total_cost), 0)     AS lifetime_spend
FROM users u
JOIN customer c ON c.user_id   = u.user_id
LEFT JOIN booking b ON b.customer_id = c.user_id
LEFT JOIN rental_agreement ra ON ra.booking_no = b.booking_no
GROUP BY u.user_id, u.first_name, u.last_name, c.loyalty_level;

-- Vehicles due for maintenance (mileage > 10000 since last service)
CREATE OR REPLACE VIEW vw_maintenance_due AS
SELECT
    v.vin, v.make, v.model, v.year, v.mileage,
    MAX(ml.service_date) AS last_service_date,
    v.mileage - COALESCE(
        (SELECT ml2.cost FROM maintenance_log ml2
         WHERE ml2.vin = v.vin ORDER BY ml2.service_date DESC LIMIT 1), 0
    ) AS mileage_since_service
FROM vehicle v
LEFT JOIN maintenance_log ml ON ml.vin = v.vin
GROUP BY v.vin
HAVING v.mileage > 10000 AND (MAX(ml.service_date) IS NULL
    OR NOW() - MAX(ml.service_date)::TIMESTAMP > INTERVAL '6 months');


-- =============================================================================
-- 5. TEMPORAL TABLES (System-Versioned History via shadow tables + triggers)
-- =============================================================================

-- ---- 5a. Temporal history for VEHICLE ----
CREATE TABLE vehicle_history (
    history_id   SERIAL      PRIMARY KEY,
    vin          VARCHAR(17) NOT NULL,
    make         VARCHAR(60),
    model        VARCHAR(60),
    year         SMALLINT,
    mileage      INT,
    daily_rate   NUMERIC(10,2),
    status       vehicle_status,
    branch_id    INT,
    changed_at   TIMESTAMP   NOT NULL DEFAULT NOW(),
    changed_by   TEXT        NOT NULL DEFAULT current_user,
    operation    CHAR(1)     NOT NULL CHECK (operation IN ('I','U','D'))
);

-- ---- 5b. Temporal history for BOOKING ----
CREATE TABLE booking_history (
    history_id  SERIAL         PRIMARY KEY,
    booking_no  INT            NOT NULL,
    customer_id INT,
    staff_id    INT,
    start_date  DATE,
    end_date    DATE,
    status      booking_status,
    changed_at  TIMESTAMP      NOT NULL DEFAULT NOW(),
    changed_by  TEXT           NOT NULL DEFAULT current_user,
    operation   CHAR(1)        NOT NULL CHECK (operation IN ('I','U','D'))
);

-- ---- 5c. Temporal history for RENTAL_AGREEMENT ----
CREATE TABLE rental_agreement_history (
    history_id         SERIAL PRIMARY KEY,
    agreement_no       INT,
    booking_no         INT,
    vin                VARCHAR(17),
    actual_start_date  DATE,
    actual_return_date DATE,
    total_cost         NUMERIC(12,2),
    changed_at         TIMESTAMP NOT NULL DEFAULT NOW(),
    changed_by         TEXT      NOT NULL DEFAULT current_user,
    operation          CHAR(1)   NOT NULL CHECK (operation IN ('I','U','D'))
);

-- ---- 5d. Temporal (valid-time) columns on CUSTOMER ----
-- Tracks when a loyalty level was valid
CREATE TABLE customer_loyalty_history (
    id            SERIAL        PRIMARY KEY,
    user_id       INT           NOT NULL REFERENCES users(user_id),
    loyalty_level loyalty_level NOT NULL,
    valid_from    TIMESTAMP     NOT NULL DEFAULT NOW(),
    valid_to      TIMESTAMP     -- NULL means currently active
);


-- =============================================================================
-- 6. STORED PROCEDURES
-- =============================================================================

-- ---- PROC 1: Create a complete booking ----
CREATE OR REPLACE PROCEDURE sp_create_booking(
    p_customer_id  INT,
    p_staff_id     INT,
    p_vin          VARCHAR(17),
    p_start_date   DATE,
    p_end_date     DATE,
    p_pickup_loc   INT,
    p_return_loc   INT,
    OUT p_booking_no     INT,
    OUT p_agreement_no   INT
)
LANGUAGE plpgsql AS $$
DECLARE
    v_days        INT;
    v_daily_rate  NUMERIC(10,2);
    v_total_cost  NUMERIC(12,2);
    v_status      vehicle_status;
    v_lic_expiry  DATE;
BEGIN
    -- Validate customer licence not expired
    SELECT licence_expiry INTO v_lic_expiry FROM customer WHERE user_id = p_customer_id;
    IF v_lic_expiry IS NULL THEN
        RAISE EXCEPTION 'CUSTOMER_NOT_FOUND: Customer % does not exist.', p_customer_id;
    END IF;
    IF v_lic_expiry < p_start_date THEN
        RAISE EXCEPTION 'LICENCE_EXPIRED: Customer % licence expires on %.', p_customer_id, v_lic_expiry;
    END IF;

    -- Validate vehicle availability
    SELECT status, daily_rate INTO v_status, v_daily_rate FROM vehicle WHERE vin = p_vin;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'VEHICLE_NOT_FOUND: VIN % does not exist.', p_vin;
    END IF;
    IF v_status <> 'available' THEN
        RAISE EXCEPTION 'VEHICLE_UNAVAILABLE: Vehicle % is currently %.', p_vin, v_status;
    END IF;

    -- Validate date range
    IF p_end_date <= p_start_date THEN
        RAISE EXCEPTION 'INVALID_DATES: end_date must be after start_date.';
    END IF;

    -- Calculate cost
    v_days       := p_end_date - p_start_date;
    v_total_cost := v_days * v_daily_rate;

    -- Insert booking
    INSERT INTO booking (customer_id, staff_id, start_date, end_date, status)
    VALUES (p_customer_id, p_staff_id, p_start_date, p_end_date, 'confirmed')
    RETURNING booking_no INTO p_booking_no;

    -- Insert rental agreement
    INSERT INTO rental_agreement (booking_no, vin, pickup_location, return_location,
                                   actual_start_date, start_mileage, total_cost)
    SELECT p_booking_no, p_vin, p_pickup_loc, p_return_loc,
           p_start_date,
           (SELECT mileage FROM vehicle WHERE vin = p_vin),
           v_total_cost
    RETURNING agreement_no INTO p_agreement_no;

    -- Mark vehicle as rented
    UPDATE vehicle SET status = 'rented', updated_at = NOW() WHERE vin = p_vin;

    RAISE NOTICE 'Booking % and Agreement % created successfully. Total cost: %',
                  p_booking_no, p_agreement_no, v_total_cost;
END;
$$;


-- ---- PROC 2: Complete / Close a Rental ----
CREATE OR REPLACE PROCEDURE sp_complete_rental(
    p_agreement_no    INT,
    p_return_mileage  INT,
    p_return_date     DATE DEFAULT CURRENT_DATE
)
LANGUAGE plpgsql AS $$
DECLARE
    v_vin          VARCHAR(17);
    v_booking_no   INT;
    v_start_mil    INT;
    v_daily_rate   NUMERIC(10,2);
    v_start_date   DATE;
    v_days         INT;
    v_total_cost   NUMERIC(12,2);
BEGIN
    -- Fetch agreement info
    SELECT ra.vin, ra.booking_no, ra.start_mileage, ra.actual_start_date
    INTO v_vin, v_booking_no, v_start_mil, v_start_date
    FROM rental_agreement ra WHERE ra.agreement_no = p_agreement_no;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'AGREEMENT_NOT_FOUND: Agreement % does not exist.', p_agreement_no;
    END IF;

    IF p_return_mileage < v_start_mil THEN
        RAISE EXCEPTION 'INVALID_MILEAGE: Return mileage (%) cannot be less than start mileage (%).',
                         p_return_mileage, v_start_mil;
    END IF;

    SELECT daily_rate INTO v_daily_rate FROM vehicle WHERE vin = v_vin;
    v_days       := p_return_date - v_start_date;
    v_total_cost := GREATEST(v_days, 1) * v_daily_rate;

    -- Update rental agreement
    UPDATE rental_agreement
    SET actual_return_date = p_return_date,
        return_mileage     = p_return_mileage,
        total_cost         = v_total_cost
    WHERE agreement_no = p_agreement_no;

    -- Update vehicle mileage and set to available
    UPDATE vehicle
    SET mileage    = p_return_mileage,
        status     = 'available',
        updated_at = NOW()
    WHERE vin = v_vin;

    -- Close booking
    UPDATE booking SET status = 'completed' WHERE booking_no = v_booking_no;

    RAISE NOTICE 'Rental Agreement % closed. Vehicle % returned. Total cost: %',
                  p_agreement_no, v_vin, v_total_cost;
END;
$$;


-- ---- PROC 3: Record a Payment ----
CREATE OR REPLACE PROCEDURE sp_record_payment(
    p_agreement_no  INT,
    p_amount        NUMERIC(12,2),
    p_method        payment_method,
    p_notes         TEXT DEFAULT NULL
)
LANGUAGE plpgsql AS $$
DECLARE
    v_total_cost   NUMERIC(12,2);
    v_paid         NUMERIC(12,2);
    v_balance      NUMERIC(12,2);
BEGIN
    SELECT total_cost INTO v_total_cost
    FROM rental_agreement WHERE agreement_no = p_agreement_no;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'AGREEMENT_NOT_FOUND: Agreement % does not exist.', p_agreement_no;
    END IF;

    SELECT COALESCE(SUM(amount), 0) INTO v_paid
    FROM payment WHERE agreement_no = p_agreement_no;

    v_balance := v_total_cost - v_paid;

    IF p_amount > v_balance + 0.01 THEN  -- allow 1 paisa tolerance
        RAISE WARNING 'OVERPAYMENT: Amount % exceeds remaining balance of %.', p_amount, v_balance;
    END IF;

    INSERT INTO payment (agreement_no, amount, method, notes)
    VALUES (p_agreement_no, p_amount, p_method, p_notes);

    RAISE NOTICE 'Payment of % recorded for Agreement %. Remaining balance: %',
                  p_amount, p_agreement_no, (v_balance - p_amount);
END;
$$;


-- ---- PROC 4: Cancel a Booking ----
CREATE OR REPLACE PROCEDURE sp_cancel_booking(p_booking_no INT)
LANGUAGE plpgsql AS $$
DECLARE
    v_status  booking_status;
    v_vin     VARCHAR(17);
BEGIN
    SELECT status INTO v_status FROM booking WHERE booking_no = p_booking_no;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'BOOKING_NOT_FOUND: Booking % does not exist.', p_booking_no;
    END IF;
    IF v_status = 'completed' THEN
        RAISE EXCEPTION 'CANNOT_CANCEL: Booking % is already completed.', p_booking_no;
    END IF;
    IF v_status = 'cancelled' THEN
        RAISE EXCEPTION 'ALREADY_CANCELLED: Booking % is already cancelled.', p_booking_no;
    END IF;

    -- Release vehicle if a rental agreement exists
    SELECT vin INTO v_vin FROM rental_agreement WHERE booking_no = p_booking_no;
    IF FOUND THEN
        UPDATE vehicle SET status = 'available', updated_at = NOW() WHERE vin = v_vin;
    END IF;

    UPDATE booking SET status = 'cancelled' WHERE booking_no = p_booking_no;
    RAISE NOTICE 'Booking % cancelled.', p_booking_no;
END;
$$;


-- ---- PROC 5: Log Maintenance and set vehicle to maintenance ----
CREATE OR REPLACE PROCEDURE sp_log_maintenance(
    p_vin         VARCHAR(17),
    p_description TEXT,
    p_cost        NUMERIC(10,2),
    p_staff_id    INT,
    p_date        DATE DEFAULT CURRENT_DATE
)
LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM vehicle WHERE vin = p_vin) THEN
        RAISE EXCEPTION 'VEHICLE_NOT_FOUND: VIN % not found.', p_vin;
    END IF;

    INSERT INTO maintenance_log (vin, service_date, description, cost, performed_by)
    VALUES (p_vin, p_date, p_description, p_cost, p_staff_id);

    UPDATE vehicle SET status = 'maintenance', updated_at = NOW() WHERE vin = p_vin;

    RAISE NOTICE 'Maintenance logged for vehicle %. Status set to maintenance.', p_vin;
END;
$$;


-- ---- PROC 6: Update Customer Loyalty Level ----
CREATE OR REPLACE PROCEDURE sp_update_loyalty(p_customer_id INT)
LANGUAGE plpgsql AS $$
DECLARE
    v_spend        NUMERIC(12,2);
    v_new_level    loyalty_level;
    v_old_level    loyalty_level;
BEGIN
    SELECT COALESCE(SUM(ra.total_cost), 0)
    INTO v_spend
    FROM booking b
    JOIN rental_agreement ra ON ra.booking_no = b.booking_no
    WHERE b.customer_id = p_customer_id AND b.status = 'completed';

    v_new_level := CASE
        WHEN v_spend >= 100000 THEN 'platinum'
        WHEN v_spend >=  50000 THEN 'gold'
        WHEN v_spend >=  20000 THEN 'silver'
        ELSE 'bronze'
    END;

    SELECT loyalty_level INTO v_old_level FROM customer WHERE user_id = p_customer_id;

    IF v_old_level IS DISTINCT FROM v_new_level THEN
        -- Close existing loyalty history record
        UPDATE customer_loyalty_history
        SET valid_to = NOW()
        WHERE user_id = p_customer_id AND valid_to IS NULL;

        -- Insert new loyalty level into history
        INSERT INTO customer_loyalty_history (user_id, loyalty_level) VALUES (p_customer_id, v_new_level);

        -- Update current record
        UPDATE customer SET loyalty_level = v_new_level WHERE user_id = p_customer_id;

        RAISE NOTICE 'Customer % loyalty upgraded from % to %.', p_customer_id, v_old_level, v_new_level;
    ELSE
        RAISE NOTICE 'Customer % loyalty level unchanged: %.', p_customer_id, v_old_level;
    END IF;
END;
$$;


-- =============================================================================
-- 7. FUNCTIONS
-- =============================================================================

-- ---- FN 1: Calculate rental cost for a booking ----
CREATE OR REPLACE FUNCTION fn_calculate_rental_cost(
    p_vin        VARCHAR(17),
    p_start_date DATE,
    p_end_date   DATE
) RETURNS NUMERIC(12,2)
LANGUAGE plpgsql STABLE AS $$
DECLARE
    v_rate  NUMERIC(10,2);
    v_days  INT;
BEGIN
    SELECT daily_rate INTO v_rate FROM vehicle WHERE vin = p_vin;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'VEHICLE_NOT_FOUND';
    END IF;
    v_days := p_end_date - p_start_date;
    IF v_days <= 0 THEN
        RAISE EXCEPTION 'INVALID_DATE_RANGE';
    END IF;
    RETURN v_days * v_rate;
END;
$$;


-- ---- FN 2: Check if vehicle is available for a date range ----
CREATE OR REPLACE FUNCTION fn_is_vehicle_available(
    p_vin        VARCHAR(17),
    p_start_date DATE,
    p_end_date   DATE
) RETURNS BOOLEAN
LANGUAGE plpgsql STABLE AS $$
DECLARE
    v_conflict INT;
BEGIN
    SELECT COUNT(*) INTO v_conflict
    FROM booking b
    JOIN rental_agreement ra ON ra.booking_no = b.booking_no
    WHERE ra.vin = p_vin
      AND b.status IN ('confirmed', 'pending')
      AND (b.start_date, b.end_date) OVERLAPS (p_start_date, p_end_date);
    RETURN v_conflict = 0;
END;
$$;


-- ---- FN 3: Get outstanding balance for a rental agreement ----
CREATE OR REPLACE FUNCTION fn_outstanding_balance(p_agreement_no INT)
RETURNS NUMERIC(12,2)
LANGUAGE plpgsql STABLE AS $$
DECLARE
    v_total  NUMERIC(12,2);
    v_paid   NUMERIC(12,2);
BEGIN
    SELECT total_cost INTO v_total FROM rental_agreement WHERE agreement_no = p_agreement_no;
    SELECT COALESCE(SUM(amount), 0) INTO v_paid FROM payment WHERE agreement_no = p_agreement_no;
    RETURN COALESCE(v_total, 0) - v_paid;
END;
$$;


-- ---- FN 4: Get vehicles overdue for return ----
CREATE OR REPLACE FUNCTION fn_overdue_vehicles()
RETURNS TABLE(agreement_no INT, vin VARCHAR(17), customer_name TEXT, due_date DATE, days_overdue INT)
LANGUAGE plpgsql STABLE AS $$
BEGIN
    RETURN QUERY
    SELECT
        ra.agreement_no,
        ra.vin,
        u.first_name || ' ' || u.last_name,
        b.end_date,
        (CURRENT_DATE - b.end_date)::INT
    FROM rental_agreement ra
    JOIN booking b ON b.booking_no = ra.booking_no
    JOIN customer c ON c.user_id = b.customer_id
    JOIN users    u ON u.user_id  = c.user_id
    WHERE b.status = 'confirmed'
      AND b.end_date < CURRENT_DATE
      AND ra.actual_return_date IS NULL
    ORDER BY b.end_date;
END;
$$;


-- ---- FN 5: Hash password (using pgcrypto) ----
CREATE OR REPLACE FUNCTION fn_hash_password(p_plain TEXT) RETURNS TEXT
LANGUAGE plpgsql IMMUTABLE AS $$
BEGIN
    RETURN crypt(p_plain, gen_salt('bf', 10));
END;
$$;


-- ---- FN 6: Verify password ----
CREATE OR REPLACE FUNCTION fn_verify_password(p_plain TEXT, p_hash TEXT) RETURNS BOOLEAN
LANGUAGE plpgsql IMMUTABLE AS $$
BEGIN
    RETURN (crypt(p_plain, p_hash) = p_hash);
END;
$$;


-- =============================================================================
-- 8. TRIGGERS
-- =============================================================================

-- ---- TRG 1: Auto-update updated_at on USERS ----
CREATE OR REPLACE FUNCTION trg_fn_update_users_timestamp()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_users_updated_at
BEFORE UPDATE ON users
FOR EACH ROW EXECUTE FUNCTION trg_fn_update_users_timestamp();


-- ---- TRG 2: Auto-update updated_at on VEHICLE ----
CREATE OR REPLACE FUNCTION trg_fn_update_vehicle_timestamp()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_vehicle_updated_at
BEFORE UPDATE ON vehicle
FOR EACH ROW EXECUTE FUNCTION trg_fn_update_vehicle_timestamp();


-- ---- TRG 3: Temporal history for VEHICLE (INSERT/UPDATE/DELETE) ----
CREATE OR REPLACE FUNCTION trg_fn_vehicle_history()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        INSERT INTO vehicle_history (vin, make, model, year, mileage, daily_rate, status, branch_id, operation)
        VALUES (OLD.vin, OLD.make, OLD.model, OLD.year, OLD.mileage, OLD.daily_rate, OLD.status, OLD.branch_id, 'D');
        RETURN OLD;
    ELSIF TG_OP = 'UPDATE' THEN
        INSERT INTO vehicle_history (vin, make, model, year, mileage, daily_rate, status, branch_id, operation)
        VALUES (OLD.vin, OLD.make, OLD.model, OLD.year, OLD.mileage, OLD.daily_rate, OLD.status, OLD.branch_id, 'U');
        RETURN NEW;
    ELSE  -- INSERT
        INSERT INTO vehicle_history (vin, make, model, year, mileage, daily_rate, status, branch_id, operation)
        VALUES (NEW.vin, NEW.make, NEW.model, NEW.year, NEW.mileage, NEW.daily_rate, NEW.status, NEW.branch_id, 'I');
        RETURN NEW;
    END IF;
END;
$$;

CREATE TRIGGER trg_vehicle_history
AFTER INSERT OR UPDATE OR DELETE ON vehicle
FOR EACH ROW EXECUTE FUNCTION trg_fn_vehicle_history();


-- ---- TRG 4: Temporal history for BOOKING ----
CREATE OR REPLACE FUNCTION trg_fn_booking_history()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    v_row booking%ROWTYPE;
BEGIN
    v_row := CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
    INSERT INTO booking_history (booking_no, customer_id, staff_id, start_date, end_date, status, operation)
    VALUES (v_row.booking_no, v_row.customer_id, v_row.staff_id,
            v_row.start_date, v_row.end_date, v_row.status,
            CASE TG_OP WHEN 'INSERT' THEN 'I' WHEN 'UPDATE' THEN 'U' ELSE 'D' END);
    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END;
$$;

CREATE TRIGGER trg_booking_history
AFTER INSERT OR UPDATE OR DELETE ON booking
FOR EACH ROW EXECUTE FUNCTION trg_fn_booking_history();


-- ---- TRG 5: Temporal history for RENTAL_AGREEMENT ----
CREATE OR REPLACE FUNCTION trg_fn_rental_history()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    v_row rental_agreement%ROWTYPE;
BEGIN
    v_row := CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
    INSERT INTO rental_agreement_history
        (agreement_no, booking_no, vin, actual_start_date, actual_return_date, total_cost, operation)
    VALUES
        (v_row.agreement_no, v_row.booking_no, v_row.vin,
         v_row.actual_start_date, v_row.actual_return_date, v_row.total_cost,
         CASE TG_OP WHEN 'INSERT' THEN 'I' WHEN 'UPDATE' THEN 'U' ELSE 'D' END);
    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END;
$$;

CREATE TRIGGER trg_rental_agreement_history
AFTER INSERT OR UPDATE OR DELETE ON rental_agreement
FOR EACH ROW EXECUTE FUNCTION trg_fn_rental_history();


-- ---- TRG 6: Prevent double booking (vehicle already booked for overlapping dates) ----
CREATE OR REPLACE FUNCTION trg_fn_prevent_double_booking()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    v_conflict INT;
BEGIN
    SELECT COUNT(*) INTO v_conflict
    FROM booking b
    JOIN rental_agreement ra ON ra.booking_no = b.booking_no
    WHERE ra.vin = NEW.vin
      AND b.booking_no <> NEW.booking_no
      AND b.status IN ('confirmed', 'pending')
      AND (b.start_date, b.end_date)
          OVERLAPS (
              (SELECT start_date FROM booking WHERE booking_no = NEW.booking_no),
              (SELECT end_date   FROM booking WHERE booking_no = NEW.booking_no)
          );
    IF v_conflict > 0 THEN
        RAISE EXCEPTION 'DOUBLE_BOOKING: Vehicle % is already booked for overlapping dates.', NEW.vin;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_prevent_double_booking
BEFORE INSERT OR UPDATE ON rental_agreement
FOR EACH ROW EXECUTE FUNCTION trg_fn_prevent_double_booking();


-- ---- TRG 7: Auto-set vehicle to maintenance when damage report is created ----
CREATE OR REPLACE FUNCTION trg_fn_damage_vehicle_status()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status = 'reported' THEN
        UPDATE vehicle SET status = 'maintenance', updated_at = NOW() WHERE vin = NEW.vin;
        RAISE NOTICE 'Vehicle % flagged for maintenance due to damage report %.', NEW.vin, NEW.report_id;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_damage_vehicle_status
AFTER INSERT ON damage_report
FOR EACH ROW EXECUTE FUNCTION trg_fn_damage_vehicle_status();


-- ---- TRG 8: Set vehicle back to available when damage report is closed ----
CREATE OR REPLACE FUNCTION trg_fn_damage_resolved()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status IN ('repaired', 'written_off') AND OLD.status <> NEW.status THEN
        IF NEW.status = 'repaired' THEN
            UPDATE vehicle SET status = 'available', updated_at = NOW() WHERE vin = NEW.vin;
        ELSIF NEW.status = 'written_off' THEN
            UPDATE vehicle SET status = 'retired', updated_at = NOW() WHERE vin = NEW.vin;
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_damage_resolved
AFTER UPDATE ON damage_report
FOR EACH ROW EXECUTE FUNCTION trg_fn_damage_resolved();


-- ---- TRG 9: Validate customer driving licence on booking ----
CREATE OR REPLACE FUNCTION trg_fn_validate_licence_on_booking()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    v_expiry DATE;
BEGIN
    SELECT licence_expiry INTO v_expiry FROM customer WHERE user_id = NEW.customer_id;
    IF v_expiry < NEW.start_date THEN
        RAISE EXCEPTION 'LICENCE_EXPIRED: Customer % driving licence expires on %, booking starts %.',
                          NEW.customer_id, v_expiry, NEW.start_date;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_validate_licence_booking
BEFORE INSERT ON booking
FOR EACH ROW EXECUTE FUNCTION trg_fn_validate_licence_on_booking();


-- ---- TRG 10: Enforce disjoint ISA constraint on USER (customer XOR staff) ----
CREATE OR REPLACE FUNCTION trg_fn_isa_user_disjoint()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.role = 'customer' AND EXISTS (SELECT 1 FROM staff WHERE user_id = NEW.user_id) THEN
        RAISE EXCEPTION 'ISA_VIOLATION: User % is already a staff member.', NEW.user_id;
    END IF;
    IF NEW.role = 'staff' AND EXISTS (SELECT 1 FROM customer WHERE user_id = NEW.user_id) THEN
        RAISE EXCEPTION 'ISA_VIOLATION: User % is already a customer.', NEW.user_id;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_isa_user_disjoint
BEFORE INSERT ON users
FOR EACH ROW EXECUTE FUNCTION trg_fn_isa_user_disjoint();


-- ---- TRG 11: Enforce disjoint ISA constraint on VEHICLE (car XOR bus) ----
CREATE OR REPLACE FUNCTION trg_fn_isa_vehicle_disjoint()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.vehicle_type = 'car' AND EXISTS (SELECT 1 FROM bus WHERE vin = NEW.vin) THEN
        RAISE EXCEPTION 'ISA_VIOLATION: Vehicle % is already a bus.', NEW.vin;
    END IF;
    IF NEW.vehicle_type = 'bus' AND EXISTS (SELECT 1 FROM car WHERE vin = NEW.vin) THEN
        RAISE EXCEPTION 'ISA_VIOLATION: Vehicle % is already a car.', NEW.vin;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_isa_vehicle_disjoint
BEFORE INSERT ON vehicle
FOR EACH ROW EXECUTE FUNCTION trg_fn_isa_vehicle_disjoint();


-- ---- TRG 12: Audit log table for sensitive changes ----
CREATE TABLE audit_log (
    audit_id     SERIAL    PRIMARY KEY,
    table_name   TEXT      NOT NULL,
    operation    CHAR(1)   NOT NULL,
    record_id    TEXT      NOT NULL,
    changed_by   TEXT      NOT NULL DEFAULT current_user,
    changed_at   TIMESTAMP NOT NULL DEFAULT NOW(),
    old_data     JSONB,
    new_data     JSONB
);

CREATE OR REPLACE FUNCTION trg_fn_audit_payment()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO audit_log (table_name, operation, record_id, old_data, new_data)
    VALUES (
        'payment',
        CASE TG_OP WHEN 'INSERT' THEN 'I' WHEN 'UPDATE' THEN 'U' ELSE 'D' END,
        COALESCE(NEW.payment_id, OLD.payment_id)::TEXT,
        CASE WHEN TG_OP <> 'INSERT' THEN row_to_json(OLD)::JSONB END,
        CASE WHEN TG_OP <> 'DELETE' THEN row_to_json(NEW)::JSONB END
    );
    RETURN COALESCE(NEW, OLD);
END;
$$;

CREATE TRIGGER trg_audit_payment
AFTER INSERT OR UPDATE OR DELETE ON payment
FOR EACH ROW EXECUTE FUNCTION trg_fn_audit_payment();


-- =============================================================================
-- 9. TRANSACTIONS (Demonstrating BEGIN/COMMIT/ROLLBACK/SAVEPOINT)
-- =============================================================================

-- ---- TXN 1: Full booking lifecycle in one transaction ----
/*
BEGIN;
    SAVEPOINT sp_booking_start;

    CALL sp_create_booking(
        1,          -- customer_id
        2,          -- staff_id
        'VIN001',   -- vin
        '2025-09-01',
        '2025-09-07',
        1,          -- pickup location
        1,          -- return location
        NULL::INT,  -- out: booking_no
        NULL::INT   -- out: agreement_no
    );

    SAVEPOINT sp_payment;

    CALL sp_record_payment(
        1,       -- agreement_no
        5000.00, -- amount
        'card'
    );

COMMIT;
*/

-- ---- TXN 2: Concurrent update with explicit row lock ----
/*
BEGIN;
    SELECT * FROM vehicle WHERE vin = 'VIN001' FOR UPDATE;
    UPDATE vehicle SET status = 'rented' WHERE vin = 'VIN001';
COMMIT;
*/

-- ---- TXN 3: Rollback example with SAVEPOINT ----
/*
BEGIN;
    SAVEPOINT sp1;

    INSERT INTO branch (branch_name, address) VALUES ('Test Branch', 'Test Address');

    SAVEPOINT sp2;

    -- Intentional constraint violation
    INSERT INTO staff (user_id, employee_no, hire_date, job_title, branch_id)
    VALUES (9999, 'EMP-TEST', NOW(), 'Test', 99999);  -- invalid branch_id

EXCEPTION WHEN foreign_key_violation THEN
    ROLLBACK TO sp2;
    RAISE NOTICE 'Rolled back to sp2. Branch insertion preserved.';

COMMIT;
*/


-- =============================================================================
-- 10. EXCEPTIONS / CUSTOM ERROR HANDLING  (as functions for demonstration)
-- =============================================================================

-- Custom exception codes follow PostgreSQL SQLSTATE convention (P0001 = RAISE)

-- Exception demo: attempt booking with expired licence
CREATE OR REPLACE FUNCTION demo_exception_expired_licence(p_customer_id INT, p_booking_start DATE)
RETURNS TEXT
LANGUAGE plpgsql AS $$
DECLARE
    v_expiry DATE;
BEGIN
    SELECT licence_expiry INTO v_expiry FROM customer WHERE user_id = p_customer_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0002',
            MESSAGE = 'Customer not found: ' || p_customer_id::TEXT,
            HINT    = 'Ensure customer is registered in the system.';
    END IF;

    IF v_expiry < p_booking_start THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0003',
            MESSAGE = 'Driving licence expired for customer ' || p_customer_id::TEXT,
            DETAIL  = 'Expiry: ' || v_expiry::TEXT || ', Booking from: ' || p_booking_start::TEXT,
            HINT    = 'Customer must renew their driving licence before booking.';
    END IF;

    RETURN 'Licence valid until ' || v_expiry::TEXT;

EXCEPTION
    WHEN SQLSTATE 'P0002' THEN
        RETURN 'ERROR: ' || SQLERRM;
    WHEN SQLSTATE 'P0003' THEN
        RETURN 'ERROR: ' || SQLERRM || ' | DETAIL: ' || PG_EXCEPTION_DETAIL;
    WHEN OTHERS THEN
        RETURN 'UNEXPECTED ERROR: ' || SQLERRM;
END;
$$;


-- Exception demo: payment over-charge guard
CREATE OR REPLACE FUNCTION demo_exception_overpayment(p_agreement_no INT, p_amount NUMERIC)
RETURNS TEXT
LANGUAGE plpgsql AS $$
DECLARE
    v_balance NUMERIC(12,2);
BEGIN
    v_balance := fn_outstanding_balance(p_agreement_no);

    IF p_amount > v_balance THEN
        RAISE EXCEPTION 'OVERPAYMENT_ERROR'
            USING DETAIL = format('Attempted: %s | Balance: %s', p_amount, v_balance),
                  HINT   = 'Reduce the payment amount.';
    END IF;

    RETURN format('Payment of %s accepted. New balance: %s', p_amount, v_balance - p_amount);

EXCEPTION
    WHEN raise_exception THEN
        RETURN 'Caught: ' || SQLERRM;
END;
$$;


-- =============================================================================
-- 11. CURSORS
-- =============================================================================

-- ---- CURSOR 1: Iterate all overdue vehicles and apply a late fee ----
CREATE OR REPLACE PROCEDURE sp_apply_late_fees(p_daily_penalty NUMERIC DEFAULT 200.00)
LANGUAGE plpgsql AS $$
DECLARE
    cur_overdue CURSOR FOR
        SELECT ra.agreement_no, ra.vin, b.end_date, b.customer_id
        FROM rental_agreement ra
        JOIN booking b ON b.booking_no = ra.booking_no
        WHERE b.status = 'confirmed'
          AND b.end_date < CURRENT_DATE
          AND ra.actual_return_date IS NULL;

    -- Corrected: Use RECORD for compatibility and to avoid "relation does not exist" error
    rec          RECORD;
    v_days_late  INT;
    v_penalty    NUMERIC(12,2);
BEGIN
    OPEN cur_overdue;
    LOOP
        FETCH cur_overdue INTO rec;
        EXIT WHEN NOT FOUND;

        v_days_late := CURRENT_DATE - rec.end_date;
        v_penalty   := v_days_late * p_daily_penalty;

        -- Record as an additional payment note
        INSERT INTO payment (agreement_no, amount, method, notes)
        VALUES (rec.agreement_no, v_penalty, 'cash',
                format('Late fee: %s days × %s/day', v_days_late, p_daily_penalty));

        RAISE NOTICE 'Late fee of % applied to agreement % (% days overdue).',
                      v_penalty, rec.agreement_no, v_days_late;
    END LOOP;
    CLOSE cur_overdue;
END;
$$;


-- ---- CURSOR 2: Batch-update loyalty levels for all customers ----
CREATE OR REPLACE PROCEDURE sp_refresh_all_loyalty()
LANGUAGE plpgsql AS $$
DECLARE
    cur_cust CURSOR FOR SELECT user_id FROM customer;
    v_uid    INT;
BEGIN
    OPEN cur_cust;
    LOOP
        FETCH cur_cust INTO v_uid;
        EXIT WHEN NOT FOUND;
        CALL sp_update_loyalty(v_uid);
    END LOOP;
    CLOSE cur_cust;
    RAISE NOTICE 'Loyalty refresh complete.';
END;
$$;


-- ---- CURSOR 3: Refcursor — return vehicle list for a branch ----
CREATE OR REPLACE FUNCTION fn_vehicles_at_branch(p_branch_id INT)
RETURNS refcursor
LANGUAGE plpgsql AS $$
DECLARE
    ref refcursor := 'branch_vehicles';
BEGIN
    OPEN ref FOR
        SELECT v.vin, v.make, v.model, v.year, v.status, v.daily_rate
        FROM vehicle v
        WHERE v.branch_id = p_branch_id
        ORDER BY v.make, v.model;
    RETURN ref;
END;
$$;

-- =============================================================================
-- 12. SAMPLE DATA
-- =============================================================================

-- BRANCHES
INSERT INTO branch (branch_name, phone, address) VALUES
    ('Mumbai Central',  '+91-22-11112222', '1, CST Road, Mumbai, Maharashtra'),
    ('Pune Station',    '+91-20-33334444', '45, Station Road, Pune, Maharashtra'),
    ('Nashik Hub',      '+91-253-5556666', '10, College Road, Nashik, Maharashtra');

-- LOCATIONS
INSERT INTO location (name, address, contact_number, branch_id) VALUES
    ('Mumbai Airport', 'T2, Chhatrapati Shivaji Airport, Mumbai', '+91-22-66660000', 1),
    ('Pune Railway Station', 'Station Rd, Pune', '+91-20-77770000', 2),
    ('Nashik Bus Stand', 'Mahamarg Bus Stand, Nashik', '+91-253-8880000', 3),
    ('Mumbai Central Branch', '1, CST Road, Mumbai', '+91-22-11112222', 1);

-- USERS (passwords are bcrypt-hashed placeholder — replace with fn_hash_password() in app)
INSERT INTO users (first_name, last_name, email, phone_no, password, role) VALUES
    ('Aarav',   'Sharma',  'aarav.sharma@email.com',    '9876543210', fn_hash_password('Pass@123'), 'customer'),
    ('Priya',   'Patil',   'priya.patil@email.com',     '9765432109', fn_hash_password('Pass@123'), 'customer'),
    ('Rohan',   'Mehta',   'rohan.mehta@email.com',     '9654321098', fn_hash_password('Pass@123'), 'customer'),
    ('Sneha',   'Joshi',   'sneha.joshi@email.com',     '9543210987', fn_hash_password('Pass@123'), 'staff'),
    ('Vikram',  'Kulkarni','vikram.kulkarni@email.com', '9432109876', fn_hash_password('Pass@123'), 'staff'),
    ('Meera',   'Desai',   'meera.desai@email.com',     '9321098765', fn_hash_password('Pass@123'), 'staff');

-- CUSTOMERS
INSERT INTO customer (user_id, driving_licence_no, licence_expiry, loyalty_level) VALUES
    (1, 'MH-0120001122', '2028-06-30', 'gold'),
    (2, 'MH-0220003344', '2027-03-15', 'silver'),
    (3, 'MH-0420005566', '2029-11-20', 'bronze');

-- STAFF
INSERT INTO staff (user_id, employee_no, hire_date, job_title, branch_id) VALUES
    (4, 'EMP-001', '2021-01-15', 'Branch Manager', 1),
    (5, 'EMP-002', '2022-06-01', 'Rental Agent',   2),
    (6, 'EMP-003', '2023-03-10', 'Fleet Supervisor',3);

-- VEHICLES
INSERT INTO vehicle (vin, make, model, year, mileage, daily_rate, status, vehicle_type, branch_id) VALUES
    ('VIN1234567890001', 'Maruti',  'Swift',     2022, 15000, 1500.00, 'available', 'car', 1),
    ('VIN1234567890002', 'Hyundai', 'Creta',     2023,  8000, 2200.00, 'available', 'car', 1),
    ('VIN1234567890003', 'Honda',   'City',      2021, 22000, 1800.00, 'available', 'car', 2),
    ('VIN1234567890004', 'Tata',    'Nexon EV',  2023,  3000, 2500.00, 'available', 'car', 2),
    ('VIN1234567890005', 'Volvo',   'B9R',       2019, 55000, 8000.00, 'available', 'bus', 3),
    ('VIN1234567890006', 'Ashok Leyland','Viking',2020, 42000, 6500.00, 'available', 'bus', 3);

-- CAR subtypes
INSERT INTO car (vin, num_doors, transmission) VALUES
    ('VIN1234567890001', 4, 'manual'),
    ('VIN1234567890002', 5, 'automatic'),
    ('VIN1234567890003', 4, 'manual'),
    ('VIN1234567890004', 5, 'automatic');

-- BUS subtypes
INSERT INTO bus (vin, sitting_capacity, axle_count) VALUES
    ('VIN1234567890005', 45, 3),
    ('VIN1234567890006', 52, 3);

-- BOOKINGS (inserted through normal INSERTs to fire triggers)
INSERT INTO booking (customer_id, staff_id, start_date, end_date, status) VALUES
    (1, 4, CURRENT_DATE,              CURRENT_DATE + 5,  'confirmed'),
    (2, 5, CURRENT_DATE + 2,          CURRENT_DATE + 10, 'confirmed'),
    (3, 6, CURRENT_DATE - 10,         CURRENT_DATE - 3,  'completed');

-- RENTAL AGREEMENTS
INSERT INTO rental_agreement (booking_no, vin, pickup_location, return_location,
                               actual_start_date, start_mileage, total_cost) VALUES
    (1, 'VIN1234567890001', 1, 4, CURRENT_DATE,      15000, 7500.00),
    (2, 'VIN1234567890003', 2, 2, CURRENT_DATE + 2,  22000, 14400.00),
    (3, 'VIN1234567890002', 1, 2, CURRENT_DATE - 10, 8000,  17600.00);

-- Close booking 3
UPDATE rental_agreement
SET actual_return_date = CURRENT_DATE - 3, return_mileage = 8700, total_cost = 15400.00
WHERE agreement_no = 3;

-- PAYMENTS
INSERT INTO payment (agreement_no, amount, method) VALUES
    (1, 7500.00, 'card'),
    (3, 15400.00, 'upi');

-- MAINTENANCE LOG
INSERT INTO maintenance_log (vin, service_date, description, cost, performed_by) VALUES
    ('VIN1234567890005', CURRENT_DATE - 30, 'Oil change & tyre rotation', 4500.00, 6),
    ('VIN1234567890001', CURRENT_DATE - 60, 'Annual service', 3200.00, 4);

-- Initial loyalty history
INSERT INTO customer_loyalty_history (user_id, loyalty_level)
SELECT user_id, loyalty_level FROM customer;

-- =============================================================================
-- END OF SCRIPT
-- =============================================================================

-- Quick sanity check queries (run manually):
-- SELECT * FROM vw_active_bookings;
-- SELECT * FROM vw_revenue_by_branch;
-- SELECT * FROM vw_fleet_summary;
-- SELECT fn_outstanding_balance(1);
-- SELECT * FROM fn_overdue_vehicles();
-- SELECT * FROM vehicle_history;
-- SELECT * FROM booking_history;
