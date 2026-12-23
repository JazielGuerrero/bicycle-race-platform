Feature: Scheduling checks for selected Rider records
  Only selected Rider UUIDs in relevant participating entries reserve their schedule.

  Scenario Outline: Overlapping and touching intervals conflict, but a one-minute gap is allowed
    Given scheduling editions run from 09:00 to <end> and 12:00 to 16:00 on the same day
    And scheduling Team Blue has registered shared Rider John in the first Edition
    When scheduling Team Cedar registers shared Rider John in the second Edition
    Then scheduling registration returns <status> with the expected entries

    Examples:
      | end   | status |
      | 13:00 | 409    |
      | 12:00 | 409    |
      | 11:59 | 201    |

  Scenario: Two Teams cannot select the same Rider in one Edition
    Given scheduling editions run from 09:00 to 13:00 and 12:00 to 16:00 on the same day
    And scheduling Team Blue has registered shared Rider John in the first Edition
    When scheduling Team Cedar registers shared Rider John in the first Edition
    Then scheduling registration returns 409 with the expected entries

  Scenario: A conflicting unselected roster member does not prevent registration
    Given scheduling editions run from 09:00 to 13:00 and 12:00 to 16:00 on the same day
    And scheduling Team Blue has registered shared Rider John in the first Edition
    When scheduling Team Cedar registers Rider Alex in the second Edition
    Then scheduling registration returns 201 with the expected entries

  Scenario Outline: Inactive participation does not reserve the Rider's schedule
    Given scheduling editions run from 09:00 to 13:00 and 12:00 to 16:00 on the same day
    And scheduling Team Blue has registered shared Rider John in the first Edition
    And the scheduling first participation is <inactive>
    When scheduling Team Cedar registers shared Rider John in the second Edition
    Then scheduling registration returns 201 with the expected entries

    Examples:
      | inactive  |
      | withdrawn |
      | cancelled |

  Scenario: Identical profiles owned by different leads remain distinct
    Given scheduling editions run from 09:00 to 13:00 and 12:00 to 16:00 on the same day
    And scheduling Team Blue has registered shared Rider John in the first Edition
    And another scheduling lead owns Team Birch and a distinct Rider named John Doe
    When scheduling Team Birch registers its own Rider John in the second Edition
    Then scheduling registration returns 201 with the expected entries
    And scheduling entry reads preserve ownership and privacy

  Scenario Outline: Selection replacement and re-entry recheck conflicts atomically
    Given scheduling editions run from 09:00 to 13:00 and 12:00 to 16:00 on the same day
    And scheduling Team Blue has registered shared Rider John in the first Edition
    And scheduling Team Cedar has an existing <state> entry selecting Alex in the second Edition
    When scheduling Cedar submits <operation> selecting shared Rider John
    Then scheduling mutation is rejected and entries remain unchanged
    When scheduling Cedar submits <operation> selecting Jamie
    Then scheduling mutation succeeds with Jamie selected

    Examples:
      | state         | operation   |
      | participating | replacement |
      | withdraw      | re-entry    |

  Scenario: Concurrent registrations cannot reserve the same Rider twice
    Given scheduling editions run from 09:00 to 13:00 and 12:00 to 16:00 on the same day
    When scheduling Blue and Cedar concurrently register shared Rider John in overlapping Editions
    Then precisely one scheduling registration succeeds and only its entry exists

  Scenario: A disqualified entry does not reserve the Rider's schedule
    Given an isolated scheduling fixture "disqualified" with a disqualified first entry and open second Edition
    When scheduling Team Cedar registers shared Rider John in the second Edition
    Then scheduling registration returns 201 with the expected entries

  Scenario Outline: An existing conflict alert disappears automatically
    Given an isolated scheduling fixture "<fixture>" with two overlapping participating entries selecting John
    When scheduling the first conflicting participation is <resolution>
    Then scheduling both entries have no conflict alerts on subsequent reads

    Examples:
      | fixture          | resolution |
      | alert_withdraw   | withdrawn  |
      | alert_cancel     | cancelled  |
