Feature: Edition cancellation preserves visibility and final state

  Scenario Outline: Owner explicitly cancels a non-final Edition
    Given an isolated cancellation Edition in "<phase>"
    When its owner requests cancellation
    Then the Edition is cancelled without changing its setup
    And its previous public visibility is preserved

    Examples:
      | phase                  |
      | draft                  |
      | planned                |
      | confirmed before start |
      | confirmed after start  |

  Scenario Outline: Insufficient participation does not cancel an Edition
    Given an isolated cancellation Edition in "<phase>"
    And fewer participating Teams than the desired minimum
    When the owner reads the Edition without requesting cancellation
    Then its status remains "<status>" despite insufficient participation

    Examples:
      | phase                      | status    |
      | planned                    | planned   |
      | at registration deadline   | confirmed |
      | confirmed before start without cancellation | confirmed |

  Scenario Outline: Cancellation is irreversible even while setup could otherwise be edited
    Given an isolated cancellation Edition in "draft"
    And its owner has cancelled it
    When the owner attempts "<mutation>" on the cancelled Edition
    Then the mutation is rejected with 409 and the cancelled state is unchanged
    And its previous public visibility is preserved

    Examples:
      | mutation       |
      | setup name     |
      | route          |
      | limits         |
      | schedule       |
      | setup PDF      |
      | publish        |
      | return to draft |
      | cancel again   |

  Scenario Outline: Cancellation locks participation during an otherwise open registration window
    Given an isolated cancellation Edition in "planned"
    And the Team Lead has a participating entry, a withdrawn entry and an unregistered Team
    And its owner has cancelled it
    When the Team Lead attempts "<mutation>" on the cancelled Edition
    Then the mutation is rejected with 409 and the cancelled state is unchanged
    And all entries remain unchanged

    Examples:
      | mutation     |
      | registration |
      | selection    |
      | withdrawal   |
      | re-entry     |

  Scenario: Prepared results and the shared PDF remain private and immutable after cancellation
    Given an isolated cancellation Edition in "prepared results"
    And the owner has prepared a result and shared results PDF
    When its owner requests cancellation
    Then the Edition is cancelled without changing its setup
    And its previous public visibility is preserved
    And the prepared result and PDF remain private and unchanged
    When the owner attempts "result" on the cancelled Edition
    Then the mutation is rejected with 409 and the cancelled state is unchanged
    And the prepared result and PDF remain private and unchanged
    When the owner attempts "results PDF" on the cancelled Edition
    Then the mutation is rejected with 409 and the cancelled state is unchanged
    And the prepared result and PDF remain private and unchanged
    When the owner attempts "complete" on the cancelled Edition
    Then the mutation is rejected with 409 and the cancelled state is unchanged
    And the prepared result and PDF remain private and unchanged

  Scenario Outline: Only the owning Organiser can cancel an Edition
    Given an isolated cancellation Edition in "planned"
    And an independent cancellation actor "<actor>"
    When that actor requests cancellation
    Then cancellation is denied with <status> and the Edition is unchanged

    Examples:
      | actor           | status |
      | other organiser | 403    |
      | team lead       | 403    |
      | public visitor  | 401    |

  Scenario: Published setup changes require a new Edition
    Given an isolated cancellation Edition in "planned"
    When the owner attempts to change its published setup
    Then the published setup change is rejected and the Edition is unchanged
    When its owner requests cancellation
    Then the Edition is cancelled without changing its setup
    When the owner creates a replacement Edition with revised setup
    Then a distinct private draft with a new Race is created
    When the owner attempts to publish the incomplete replacement
    Then publication is rejected with 422 and the replacement is unchanged
    When the owner saves complete revised setup and publishes the replacement
    Then the replacement is planned and public while the cancelled Edition is unchanged
