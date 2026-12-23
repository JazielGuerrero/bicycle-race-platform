Feature: Registration deadline and historical Edition entry details

  Scenario Outline: Deadline uses the Edition's local calendar date
    Given the deadline test clock is set to "<setup_time>"
    And an independently published Edition starts at "<start>" and ends at "<end>" in "<zone>"
    When the anonymous visitor reads the deadline Edition
    Then the Edition is "planned" with registration deadline "<deadline>"

    Examples:
      | setup_time          | start                     | end                       | zone                | deadline             |
      | 2027-06-28 00:00:00 | 2027-07-20T00:30:00+12:00 | 2027-07-20T05:00:00+12:00 | Pacific/Auckland    | 2027-07-06T00:00:00Z |
      | 2027-06-28 00:00:00 | 2027-07-20T21:00:00-07:00 | 2027-07-20T23:00:00-07:00 | America/Los_Angeles | 2027-07-06T00:00:00Z |
      | 2027-06-28 00:00:00 | 2027-07-20T09:00:00+02:00 | 2027-07-20T18:00:00+02:00 | Europe/Paris        | 2027-07-06T00:00:00Z |
      | 2027-03-13 00:00:00 | 2027-04-04T09:00:00+02:00 | 2027-04-04T18:00:00+02:00 | Europe/Paris        | 2027-03-21T00:00:00Z |

  Scenario Outline: Confirmation is automatic despite insufficient Teams
    Given the deadline test clock is set to "2027-06-28 00:00:00"
    And the deadline Edition is independently prepared as "<initial>"
    And the Edition has no entries and requires at least two Teams
    When the deadline test clock is set to "<instant>" and the owner reads the Edition
    Then the Edition is "<expected>" with registration deadline "2027-07-06T00:00:00Z"
    And the Edition has no entries and requires at least two Teams
    And its deadline visibility is "<visibility>"

    Examples:
      | initial   | instant             | expected  | visibility |
      | planned   | 2027-07-05 23:59:59 | planned   | public     |
      | planned   | 2027-07-06 00:00:00 | confirmed | public     |
      | planned   | 2027-07-06 00:00:01 | confirmed | public     |
      | cancelled | 2027-07-06 00:00:00 | cancelled | public     |
      | cancelled | 2027-07-06 00:00:01 | cancelled | public     |
      | draft     | 2027-07-06 00:00:00 | draft     | private    |
      | draft     | 2027-07-06 00:00:01 | draft     | private    |

  Scenario Outline: Registration, re-entry and selection changes close at the exact deadline
    Given the deadline test clock is set to "2027-06-28 00:00:00"
    And the deadline Edition is independently prepared as "planned"
    And an independent Team Lead has an eligible roster prepared for "<operation>"
    When the deadline test clock is set to "<instant>" and the lead requests "<operation>"
    Then the deadline mutation returns <status> and the expected entry is persisted
    And the deadline Edition has status "<edition_status>"

    Examples:
      | operation    | instant             | status | edition_status |
      | registration | 2027-07-05 23:59:59 | 201    | planned        |
      | registration | 2027-07-06 00:00:00 | 409    | confirmed      |
      | registration | 2027-07-06 00:00:01 | 409    | confirmed      |
      | re-entry     | 2027-07-05 23:59:59 | 200    | planned        |
      | re-entry     | 2027-07-06 00:00:00 | 409    | confirmed      |
      | re-entry     | 2027-07-06 00:00:01 | 409    | confirmed      |
      | selection    | 2027-07-05 23:59:59 | 200    | planned        |
      | selection    | 2027-07-06 00:00:00 | 409    | confirmed      |
      | selection    | 2027-07-06 00:00:01 | 409    | confirmed      |

  Scenario: Frozen Edition details survive profile maintenance for another Edition
    Given the deadline test clock is set to "2027-06-28 00:00:00"
    And the deadline Edition is independently prepared as "planned"
    And an independent Team Lead has an eligible roster prepared for "selection"
    And the same Team has an entry in a later planned Edition
    When the deadline test clock is set to "2027-07-05 23:59:59" and the lead renames profiles to "Cedar Wheel Club" and "Zoe Doe"
    Then both entries show those profile names and remain unfrozen
    When the deadline test clock is set to "2027-07-06 00:00:00" and the lead reads the first entry
    Then the first entry is frozen with the predeadline names and selected Rider UUIDs
    When the deadline test clock is set to "2027-07-06 00:00:00" and the lead renames profiles to "Silver Wheel Club" and "Aaron Doe"
    Then the first entry is frozen with the predeadline names and selected Rider UUIDs
    And the later entry shows the latest profile names and remains unfrozen
    When the deadline test clock is set to "2027-07-06 00:00:01" and the lead renames profiles to "River Wheel Club" and "Morgan Doe"
    Then the first entry is frozen with the predeadline names and selected Rider UUIDs
    And the later entry shows the latest profile names and remains unfrozen
