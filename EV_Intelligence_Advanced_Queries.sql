

-- QUERY 10: Categorize states using CASE WHEN
SELECT
    State,
    SUM(Registrations) AS Total_Registrations,
    CASE
        WHEN SUM(Registrations) >= 100000 THEN 'High Adoption'
        WHEN SUM(Registrations) >= 25000 THEN 'Medium Adoption'
        ELSE 'Low Adoption'
    END AS Adoption_Category
FROM ev_registrations
WHERE Year = 2025
GROUP BY State
ORDER BY Total_Registrations DESC;


-- QUERY 11: States above average registrations
SELECT
    State,
    SUM(Registrations) AS Total_Registrations
FROM ev_registrations
WHERE Year = 2025
GROUP BY State
HAVING SUM(Registrations) > (
    SELECT AVG(State_Total)
    FROM (
        SELECT SUM(Registrations) AS State_Total
        FROM ev_registrations
        WHERE Year = 2025
        GROUP BY State
    )
)
ORDER BY Total_Registrations DESC;


-- QUERY 12: CTE for top 10 states
WITH State_EV AS (
    SELECT
        State,
        SUM(Registrations) AS Total_Registrations
    FROM ev_registrations
    WHERE Year = 2025
    GROUP BY State
)
SELECT *
FROM State_EV
ORDER BY Total_Registrations DESC
LIMIT 10;


-- QUERY 13: Rank states using a window function
WITH State_EV AS (
    SELECT
        State,
        SUM(Registrations) AS Total_Registrations
    FROM ev_registrations
    WHERE Year = 2025
    GROUP BY State
)
SELECT
    State,
    Total_Registrations,
    RANK() OVER (
        ORDER BY Total_Registrations DESC
    ) AS State_Rank
FROM State_EV
ORDER BY State_Rank;

