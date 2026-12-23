Feature: Team registration and Edition capacity
  Team Leads register owned roster selections directly in planned Editions.

  Scenario Outline: Exact Edition Rider limits and minimum Team count
    Given a registration Edition with 3 to 4 Teams and 2 to 3 Riders
    And two independent registration Teams with four roster Riders each
    When the first registration Team selects <count> Riders
    Then registration succeeds with <count> selected Riders in the first Edition
    And the Edition has exactly 1 participating entry

    Examples:
      | count |
      | 2     |
      | 3     |

  Scenario Outline: Invalid selections preserve existing participation
    Given a registration Edition with 1 to 3 Teams and 2 to 3 Riders
    And two independent registration Teams with four roster Riders each
    And the second registration Team already participates
    When the first registration Team submits a <selection> selection
    Then registration fails with 422 and all entries are unchanged

    Examples:
      | selection         |
      | below minimum     |
      | above maximum     |
      | duplicate Rider   |
      | owned nonmember   |
      | foreign Rider     |

  Scenario: Each Edition enforces its own Team capacity and Rider limits
    Given a registration Edition with 1 to 1 Teams and 2 to 3 Riders
    And another registration Edition with 1 to 2 Teams and 1 to 1 Riders
    And two independent registration Teams with four roster Riders each
    And the second registration Team already participates
    When the first registration Team selects 2 Riders
    Then registration fails with 409 and all entries are unchanged
    When the first registration Team selects 2 Riders in the other Edition
    Then registration fails with 422 and all entries are unchanged
    When the first registration Team selects 1 Riders in the other Edition
    Then registration succeeds with 1 selected Riders in the other Edition
    When the second registration Team selects 1 Riders in the other Edition
    Then registration succeeds with 1 selected Riders in the other Edition
    And the Edition has exactly 2 participating entries

  Scenario Outline: Duplicate creation preserves the original entry and selection
    Given a registration Edition with 1 to 3 Teams and 2 to 3 Riders
    And two independent registration Teams with four roster Riders each
    And the first registration Team has an entry in <state> status
    When the first registration Team selects 3 Riders
    Then registration fails with 409 and all entries are unchanged

    Examples:
      | state         |
      | participating |
      | withdraw      |

  Scenario: Re-entry updates the same withdrawn entry
    Given a registration Edition with 1 to 1 Teams and 2 to 3 Riders
    And two independent registration Teams with four roster Riders each
    And the first registration Team has an entry in withdraw status
    When the first registration Team re-enters with three Riders
    Then the same entry participates with three selected Riders
    And the Edition has exactly 1 participating entry

  Scenario Outline: Registration requires the owning Team Lead
    Given a registration Edition with 1 to 3 Teams and 2 to 3 Riders
    And two independent registration Teams with four roster Riders each
    And the second registration Team already participates
    When the <actor> attempts registration of the first Team
    Then registration fails with <status> and all entries are unchanged

    Examples:
      | actor             | status |
      | other Team Lead   | 403    |
      | Edition Organiser | 403    |
      | anonymous visitor | 401    |

  Scenario: A private draft does not become discoverable through registration
    Given a private registration draft
    And two independent registration Teams with four roster Riders each
    When the first registration Team selects 2 Riders
    Then draft registration is rejected and all entries are unchanged
    And the registration draft remains private

  Scenario: A cancelled Edition cannot accept registration
    Given a registration Edition with 1 to 3 Teams and 2 to 3 Riders
    And two independent registration Teams with four roster Riders each
    And the second registration Team already participates
    And the registration Edition is cancelled
    When the first registration Team selects 2 Riders
    Then registration fails with 409 and all entries are unchanged

  Scenario: Concurrent registration for the final place is atomic
    Given a registration Edition with 1 to 2 Teams and 2 to 3 Riders
    And two independent registration Teams with four roster Riders each
    And an independent third registration Team occupies one place
    When both registration Teams concurrently select two Riders
    Then exactly one registration succeeds and the other fails with 409
    And the Edition has exactly 2 participating entries

  Scenario Outline: Registration at controlled deadline and final lifecycle states
    Given an isolated registration time fixture for <fixture>
    When the first registration Team selects 2 Riders
    Then registration fails with 409 and all entries are unchanged

    Examples:
      | fixture              |
      | at_deadline          |
      | after_deadline       |
      | completed            |
      | disqualified_entry   |

  Scenario: Registration immediately before the deadline
    Given an isolated registration time fixture for before_deadline
    When the first registration Team selects 2 Riders
    Then registration succeeds with 2 selected Riders in the first Edition
    And the Edition has exactly 1 participating entry
