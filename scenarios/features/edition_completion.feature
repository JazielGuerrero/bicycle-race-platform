Feature: Explicit Edition completion and publication of Team Results
  Only the owning Organiser can complete a confirmed Edition strictly after
  start, publishing its recorded Team Results and shared PDF together.

  Scenario Outline: Complete before scheduled end
    Given an independently prepared completion Edition with "<entries>" entries and "all results and PDF"
    And the completion clock is "during race"
    When the owner requests Edition completion
    Then completion publishes the Edition, eligible results and shared PDF

    Examples:
      | entries                |
      | participating          |
      | including exclusions   |

  Scenario Outline: Reject incomplete or premature completion
    Given an independently prepared completion Edition with "participating" entries and "<preparation>"
    And the completion clock is "<time>"
    When the owner requests Edition completion
    Then completion is rejected with 409 and preparation remains private and unchanged

    Examples:
      | preparation             | time          |
      | missing result          | during race   |
      | missing PDF             | during race   |
      | all results and PDF     | before start  |
      | all results and PDF     | exactly start |

  Scenario: Passing scheduled end does not complete an Edition
    Given an independently prepared completion Edition with "participating" entries and "all results and PDF"
    And the completion clock is "after end"
    When a visitor reads the Edition without requesting completion
    Then the Edition remains confirmed and preparation remains private and unchanged

  Scenario Outline: Only the owner can complete
    Given an independently prepared completion Edition with "participating" entries and "all results and PDF"
    And the completion clock is "during race"
    When the <actor> requests Edition completion
    Then completion is rejected with <status> and preparation remains private and unchanged

    Examples:
      | actor           | status |
      | other organiser | 403    |
      | team lead       | 403    |
      | visitor         | 401    |

  Scenario: Invalid lifecycle transition from a cancelled Edition
    Given an independently prepared completion Edition with "participating" entries and "all results and PDF"
    And the completion clock is "during race"
    And the owner has cancelled the completion Edition
    When the owner requests Edition completion
    Then completion is rejected with 409 and preparation remains private and unchanged

  Scenario Outline: Completed Editions reject all subsequent mutations
    Given an independently prepared completion Edition with "including exclusions" entries and "all results and PDF"
    And the completion clock is "during race"
    And the owner has completed the completion Edition
    When a <mutation> mutation is attempted on the completed Edition
    Then the mutation returns 409 and the completed Edition is unchanged

    Examples:
      | mutation              |
      | name                  |
      | schedule              |
      | limits                |
      | route                 |
      | responsible organiser |
      | setup PDF             |
      | result correction     |
      | results PDF           |
      | cancel                |
      | draft                 |
      | planned               |
      | confirmed             |
      | completed             |
      | register              |
      | selection             |
      | withdraw              |
      | re-enter              |
