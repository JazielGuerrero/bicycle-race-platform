Feature: Owning Organisers prepare Team Results
  Results are private until completion and may be prepared strictly after start.

  Scenario Outline: Result preparation at the scheduled start boundary
    Given an independent results Edition with "participating" entries
    And the results fixture clock is "<time>"
    When the owner writes result '{"outcome":"finished","position":1,"duration_seconds":"16338"}' for entry 1
    Then the result write returns <status> and the owner reads the expected results

    Examples:
      | time         | status |
      | before start | 409    |
      | exactly start| 409    |
      | after start  | 201    |

  Scenario Outline: Invalid finished or DNF payload preserves a prepared result
    Given an independent results Edition with "participating" entries
    And the results fixture clock is "after start"
    And the owner has a prepared finished result for entry 1
    When the owner writes result '<payload>' for entry 1
    Then the result write returns 422 and the owner reads the expected results

    Examples:
      | payload                                                                  |
      | {"outcome":"finished","duration_seconds":"16338"}                        |
      | {"outcome":"finished","position":0,"duration_seconds":"16338"}           |
      | {"outcome":"finished","position":-1,"duration_seconds":"16338"}          |
      | {"outcome":"finished","position":1.5,"duration_seconds":"16338"}         |
      | {"outcome":"finished","position":"1","duration_seconds":"16338"}         |
      | {"outcome":"finished","position":true,"duration_seconds":"16338"}        |
      | {"outcome":"finished","position":null,"duration_seconds":"16338"}        |
      | {"outcome":"finished","position":1}                                      |
      | {"outcome":"finished","position":1,"duration_seconds":"0"}               |
      | {"outcome":"finished","position":1,"duration_seconds":"-1"}              |
      | {"outcome":"finished","position":1,"duration_seconds":"1.5"}             |
      | {"outcome":"finished","position":1,"duration_seconds":"1.0"}             |
      | {"outcome":"finished","position":1,"duration_seconds":16338}             |
      | {"outcome":"finished","position":1,"duration_seconds":true}              |
      | {"outcome":"finished","position":1,"duration_seconds":null}              |
      | {"outcome":"did_not_finish","position":1}                                |
      | {"outcome":"did_not_finish","duration_seconds":"16338"}                  |
      | {"outcome":"did_not_finish","position":null}                             |
      | {"outcome":"did_not_finish","duration_seconds":null}                     |

  Scenario Outline: Durations beyond the scheduled length are saved precisely
    Given an independent results Edition with "participating" entries
    And the results fixture clock is "after start"
    When the owner writes result '{"outcome":"finished","position":1,"duration_seconds":"<duration>"}' for entry 1
    Then the result write returns 201 and the owner reads the expected results

    Examples:
      | duration         |
      | 86401            |
      | 9007199254740993 |

  Scenario: Tied and nonconsecutive positions independently of duration, followed by DNF
    Given an independent results Edition with "participating" entries
    And the results fixture clock is "after start"
    When the owner writes result '{"outcome":"did_not_finish"}' for entry 4
    Then the result write returns 201 and the owner reads the expected results
    When the owner writes result '{"outcome":"finished","position":5,"duration_seconds":"1000"}' for entry 3
    Then the result write returns 201 and the owner reads the expected results
    When the owner writes result '{"outcome":"finished","position":1,"duration_seconds":"16338"}' for entry 2
    Then the result write returns 201 and the owner reads the expected results
    When the owner writes result '{"outcome":"finished","position":1,"duration_seconds":"17000"}' for entry 1
    Then the result write returns 201 and the owner reads the expected results

  Scenario: Owner corrects a result while preparation remains private
    Given an independent results Edition with "participating" entries
    And the results fixture clock is "after start"
    And the owner has a prepared finished result for entry 1
    When the owner writes result '{"outcome":"finished","position":3,"duration_seconds":"16400"}' for entry 1
    Then the result write returns 200 and the owner reads the expected results
    When the owner writes result '{"outcome":"did_not_finish"}' for entry 1
    Then the result write returns 200 and the owner reads the expected results
    When anonymous, other Organiser and Team Lead visitors request the individual result and collection
    Then all private results reads return 404

  Scenario Outline: Ineligible entry cannot receive a result
    Given an independent results Edition with "<entry_status>" entries
    And the results fixture clock is "after start"
    When the owner writes result '{"outcome":"did_not_finish"}' for entry 1
    Then the result write returns 409 and the owner reads the expected results

    Examples:
      | entry_status |
      | withdraw     |
      | disqualified |

  Scenario Outline: Unknown and wrong-Edition entries cannot receive a result
    Given an independent results Edition with "participating" entries
    And the results fixture clock is "after start"
    And the owner has a prepared finished result for entry 1
    When the owner writes a DNF result for a "<target>" entry
    Then the result write returns 404 and the owner reads the expected results

    Examples:
      | target        |
      | unknown       |
      | wrong Edition |

  Scenario Outline: Final Editions reject result corrections
    Given an independent results Edition with "participating" entries
    And the results fixture clock is "after start"
    And the results Edition is "<final_state>" with prepared results
    When the owner writes result '{"outcome":"did_not_finish"}' for entry 1
    Then the result write returns 409 and the owner reads the expected results

    Examples:
      | final_state |
      | cancelled   |
      | completed   |

  Scenario Outline: Unauthorized clients cannot create or replace results
    Given an independent results Edition with "participating" entries
    And the results fixture clock is "after start"
    And the owner has a prepared finished result for entry 1
    When the "<actor>" writes a DNF result for entry <entry>
    Then the result write returns <status> and the owner reads the expected results

    Examples:
      | actor           | entry | status |
      | anonymous       | 1     | 401    |
      | anonymous       | 2     | 401    |
      | other organiser | 1     | 403    |
      | other organiser | 2     | 403    |
      | team lead       | 1     | 403    |
      | team lead       | 2     | 403    |
