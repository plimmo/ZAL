-- DESTRUCTIVE: drops all ZAL tables and their dependent objects.
-- Local development reset only; verify the database target before running.
DROP TABLE IF EXISTS
    balance_transactions,
    user_balance,
    notifications,
    attendance,
    reviews,
    trial_requests,
    competition_registrations,
    competitions,
    bookings,
    classes,
    user_memberships,
    memberships,
    promotions,
    trainers,
    directions,
    users
CASCADE;
