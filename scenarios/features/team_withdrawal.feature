Feature: Whole-Team withdrawal and validated re-entry
  Background:
    Given an isolated open Edition with one place and a participating Team

  Scenario: Early withdrawal releases the place and the same entry can return
    When the owning lead requests whole-Team withdrawal
    Then the entry becomes withdraw and is visible in the entry collections
    And the organiser sees no participating Team in the Edition
    When the owning lead attempts re-entry selecting an alternate valid selection
    Then the entry becomes participating and is visible in the entry collections

  Scenario: Another Team takes the released place
    When the owning lead requests whole-Team withdrawal
    Then the entry becomes withdraw and is visible in the entry collections
    When a second lead registers a Team for the released place
    Then the second Team participates alongside the withdrawn record
    When the owning lead attempts re-entry selecting an alternate valid selection
    Then the participation mutation fails with 409 and all saved entries remain unchanged

  Scenario Outline: Invalid re-entry selection
    Given the original entry has been withdrawn
    When the owning lead attempts re-entry selecting <selection>
    Then the participation mutation fails with 422 and all saved entries remain unchanged

    Examples:
      | selection       |
      | too few Riders  |
      | too many Riders |

  Scenario: Re-entry checks overlapping Rider participation
    Given the original entry has been withdrawn
    And its selected Rider participates in another overlapping Edition
    When the owning lead attempts re-entry selecting the original selection
    Then the participation mutation fails with 409 and all saved entries remain unchanged
    And the error identifies the conflicting Rider and Edition

  Scenario Outline: Withdrawal and re-entry require the owning lead
    Given the original entry is <state>
    When a visitor identified as <actor> requests <action>
    Then the participation mutation fails with <code> and all saved entries remain unchanged

    Examples:
      | state         | actor          | action                | code |
      | participating | other lead     | whole-Team withdrawal | 403  |
      | withdraw      | other lead     | re-entry              | 403  |
      | participating | anonymous user | whole-Team withdrawal | 401  |
      | withdraw      | anonymous user | re-entry              | 401  |

  Scenario Outline: Invalid entry transitions and duplicate registration
    Given the original entry is <state>
    When the owning lead requests <action>
    Then the participation mutation fails with 409 and all saved entries remain unchanged

    Examples:
      | state         | action                |
      | participating | re-entry              |
      | withdraw      | whole-Team withdrawal |
      | participating | duplicate registration |
      | withdraw      | duplicate registration |

  Scenario: Withdrawal retains the Team and its other Edition entry
    Given the same Team participates in a different non-overlapping Edition
    When the owning lead requests whole-Team withdrawal
    Then the entry becomes withdraw and is visible in the entry collections
    And the same Team and its other Edition entry are unchanged

  Scenario: Withdrawal is prohibited in a cancelled Edition
    Given the organiser has cancelled the Edition
    When the owning lead requests whole-Team withdrawal
    Then the participation mutation fails with 409 and all saved entries remain unchanged

  Scenario Outline: Withdrawal around the registration deadline and start
    Given the isolated server clock is frozen at <instant>
    When the owning lead requests whole-Team withdrawal
    Then the entry becomes <outcome> and is visible in the entry collections
    And the organiser sees no participating Team in the Edition
    When the owning lead requests whole-Team withdrawal
    Then the participation mutation fails with 409 and all saved entries remain unchanged

    Examples:
      | instant               | outcome      |
      | registration deadline | withdraw     |
      | just after deadline   | disqualified |
      | just before start     | disqualified |

  Scenario Outline: Withdrawal closes at scheduled start
    Given the isolated server clock is frozen at <instant>
    When the owning lead requests whole-Team withdrawal
    Then the participation mutation fails with 409 and all saved entries remain unchanged

    Examples:
      | instant           |
      | scheduled start   |
      | just after start  |

  Scenario Outline: Registration never reopens for a withdrawn Team
    Given the original entry has been withdrawn
    And the isolated server clock is frozen at <instant>
    When the owning lead requests re-entry
    Then the participation mutation fails with 409 and all saved entries remain unchanged
    When the owning lead requests duplicate registration
    Then the participation mutation fails with 409 and all saved entries remain unchanged

    Examples:
      | instant               |
      | registration deadline |
      | just after deadline   |

  Scenario: A late-withdrawal disqualified Team cannot re-enter
    Given the isolated server clock is frozen at just after deadline
    When the owning lead requests whole-Team withdrawal
    Then the entry becomes disqualified and is visible in the entry collections
    And the organiser sees no participating Team in the Edition
    When the owning lead requests re-entry
    Then the participation mutation fails with 409 and all saved entries remain unchanged
    When the owning lead requests duplicate registration
    Then the participation mutation fails with 409 and all saved entries remain unchanged
    When a new Team attempts registration after the deadline
    Then the participation mutation fails with 409 and all saved entries remain unchanged
    And the new lead has no entries

  Scenario Outline: Participation changes close at the registration deadline
    Given the same Team participates in a different non-overlapping Edition
    And the isolated server clock is frozen at <instant>
    When the owning lead requests selection replacement
    Then the participation mutation fails with 409 and all saved entries remain unchanged
    When the owning lead requests whole-Team withdrawal
    Then the entry becomes <outcome> and is visible in the entry collections
    And the same Team and its other Edition entry are unchanged

    Examples:
      | instant               | outcome      |
      | registration deadline | withdraw     |
      | just after deadline   | disqualified |
