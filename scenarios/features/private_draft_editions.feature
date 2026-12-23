Feature: Private draft Editions

  Background:
    Given a signed-in draft owner

  Scenario: Create a private draft with only the required setup
    When the owner creates an Edition with a name and setup PDF
    Then the saved Edition is an owned one_day draft with exactly one Race and no optional setup
    And the owner can download the original setup PDF
    And the draft is absent from the public Edition collection

  Scenario Outline: Reject creation without mandatory multipart parts
    Given the owner's current Edition collection
    When the owner requests draft creation without the <part>
    Then the response is a 422 error
    And the owner's Edition collection is unchanged

    Examples:
      | part           |
      | name           |
      | setup_document |

  Scenario Outline: Maintain drafts after proposed deadlines
    Given the owner has a private draft
    When the owner saves setup with the <deadline> deadline already passed
    Then the draft reflects the proposed setup and unchanged Race
    When the owner edits the draft name again
    Then the draft reflects the proposed setup and unchanged Race

    Examples:
      | deadline     |
      | publication  |
      | registration |

  Scenario: Edit all setup fields of an owned draft
    Given the owner has a private draft
    When the owner saves complete proposed setup for a future Edition
    Then the draft reflects the proposed setup and unchanged Race
    When the owner replaces the setup PDF
    Then the replacement metadata and bytes are saved and the other setup is unchanged

  Scenario Outline: Private draft reads and mutations are restricted
    Given a complete private draft and an independent <actor> client
    When the <actor> lists public Editions
    Then the draft is absent from the returned collection
    When the <actor> requests the private draft
    Then the response is a 404 error
    When the <actor> downloads the private setup PDF
    Then the response is a 404 error
    When the <actor> attempts to edit the draft
    Then the response is a <status> error
    And the draft and original PDF are unchanged
    When the <actor> attempts to replace the setup PDF
    Then the response is a <status> error
    And the draft and original PDF are unchanged

    Examples:
      | actor             | status |
      | anonymous visitor | 401    |
      | team lead         | 403    |
      | other organiser   | 403    |

  Scenario: A Team cannot register for a complete private draft
    Given a complete private draft and an independent team lead client
    And the team lead owns a Team with eligible Riders on its roster
    When the team lead requests registration for the private draft
    Then registration is rejected and no entry is saved
    And the draft and original PDF are unchanged
