Feature: Explicit publication of an Edition
  Background:
    Given a signed-in draft owner

  Scenario: Publish complete setup and open registration
    Given a complete private draft for publication
    And an eligible Team for publication registration
    When the owner requests publication
    Then the Edition is planned with the computed deadline
    And the published setup and original PDF are public
    When the eligible Team registers for the published Edition
    Then registration creates a participating entry

  Scenario Outline: Reject publication with an incomplete draft
    Given a complete private draft for publication
    And the draft is missing "<field>"
    When the owner requests publication
    Then the response is a 422 error
    And the draft remains private and unchanged

    Examples:
      | field                            |
      | edition_year                     |
      | responsible_organiser_identifier |
      | scheduled_start                  |
      | scheduled_end                    |
      | time_zone                        |
      | route_text                       |
      | min_teams                        |
      | max_teams                        |
      | min_riders_per_team              |
      | max_riders_per_team              |

  Scenario Outline: Reject invalid schedule setup
    Given a complete private draft for publication
    When the owner submits a schedule with "<problem>"
    Then the response is a 422 error
    And the draft remains private and unchanged

    Examples:
      | problem            |
      | equal end          |
      | reversed end       |
      | next local date    |
      | invalid time zone  |
      | mismatched offset  |

  Scenario Outline: Publication requires the owning Organiser
    Given a complete private draft and an independent <actor> client
    When the independent client requests publication
    Then the response is a <status> error
    And the draft remains private and unchanged

    Examples:
      | actor             | status |
      | anonymous visitor | 401    |
      | team lead         | 403    |
      | other organiser   | 403    |

  Scenario: Reject a mixed publication and setup request
    Given a complete private draft for publication
    When the owner requests publication together with a name change
    Then the response is a 422 error
    And the draft remains private and unchanged

  Scenario Outline: Published setup cannot be changed
    Given the owner has published a complete Edition
    When the owner attempts to change published "<field>"
    Then the response is a 409 error
    And the published setup and original PDF are public

    Examples:
      | field                            |
      | name                             |
      | edition_year                     |
      | responsible_organiser_identifier |
      | scheduled_start                  |
      | scheduled_end                    |
      | time_zone                        |
      | route_text                       |
      | min_teams                        |
      | max_teams                        |
      | min_riders_per_team              |
      | max_riders_per_team              |
      | setup_document                   |
      | status                           |

  Scenario: Reject publication after the publication cutoff
    Given a complete draft past the publication cutoff
    When the owner requests publication
    Then the response is a 409 error
    And the draft remains private and unchanged

  Scenario Outline: Mandatory creation inputs cannot be omitted
    Given the owner's current Edition collection
    When the owner requests draft creation without the <part>
    Then the response is a 422 error
    And the owner's Edition collection is unchanged

    Examples:
      | part           |
      | name           |
      | setup_document |

  Scenario Outline: Reject clearing mandatory or server-controlled setup
    Given a complete private draft for publication
    When the owner attempts to clear "<field>" through draft PATCH
    Then the response is a 422 error
    And the draft remains private and unchanged

    Examples:
      | field                 |
      | name                  |
      | type                  |
      | owner_user_identifier |
      | setup_document        |

  Scenario: A cancelled published Edition cannot reopen registration
    Given the owner has published a complete Edition
    And an eligible Team for publication registration
    And the owner cancels the published Edition
    When the owner requests publication
    Then the response is a 409 error
    And the published setup and original PDF are public
    When the eligible Team registers for the published Edition
    Then the response is a 409 error
    And no registration entry exists for the eligible Team
