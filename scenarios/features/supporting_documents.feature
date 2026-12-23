Feature: Supporting PDFs
  Background:
    Given independent document owner, other organiser and visitor clients

  Scenario Outline: Setup PDF validation at draft creation
    When the document owner creates a draft with a "<file>" setup PDF
    Then draft creation returns <status> and persists only a valid document

    Examples:
      | file    | status |
      | maximum | 201    |
      | excess  | 413    |
      | non-PDF | 415    |
      | missing | 422    |

  Scenario Outline: Setup replacement validates the file and preserves the current document on rejection
    Given the document owner has a draft with a setup PDF
    When the owner uploads a "<file>" setup document
    Then the setup upload returns <status> and the current document is correct

    Examples:
      | file    | status |
      | maximum | 200    |
      | excess  | 413    |
      | non-PDF | 415    |
      | missing | 422    |

  Scenario: Setup becomes public on publication and remains locked
    Given the document owner has a draft with a setup PDF
    When the visitor requests the setup PDF
    Then the document response is a 404 error
    When the other organiser requests the setup PDF
    Then the document response is a 404 error
    When the owner requests the setup PDF
    Then the current setup PDF is downloaded privately
    When the document owner publishes the complete draft
    Then the Edition is planned
    When the visitor requests the setup PDF
    Then the current setup PDF is downloaded publicly
    When the owner uploads a "maximum" setup document
    Then the setup upload returns 409 and the current document is correct

  Scenario Outline: Setup management requires the owning Organiser
    Given the document owner has a draft with a setup PDF
    When the <actor> uploads a "maximum" setup document
    Then the setup upload returns <status> and the current document is correct

    Examples:
      | actor           | status |
      | other organiser | 403    |
      | visitor         | 401    |

  Scenario: A cancelled private draft cannot replace or expose its setup
    Given the document owner has a draft with a setup PDF
    When the document owner requests Edition status "cancelled"
    Then the Edition is cancelled
    When the owner uploads a "maximum" setup document
    Then the setup upload returns 409 and the current document is correct
    When the visitor requests the setup PDF
    Then the document response is a 404 error

  Scenario Outline: First results PDF validates format and size
    Given a published document Edition with two participating Teams after start
    When the owner uploads a "<file>" results document
    Then the results upload returns <status> and the current document is correct

    Examples:
      | file    | status |
      | maximum | 201    |
      | excess  | 413    |
      | non-PDF | 415    |
      | missing | 422    |

  Scenario Outline: Results replacement validates format and size
    Given a published document Edition with two participating Teams after start
    And a shared results PDF is prepared
    When the owner uploads a "<file>" results document
    Then the results upload returns <status> and the current document is correct

    Examples:
      | file    | status |
      | maximum | 200    |
      | excess  | 413    |
      | non-PDF | 415    |
      | missing | 422    |

  Scenario Outline: Results management requires the owning Organiser
    Given a published document Edition with two participating Teams after start
    And a shared results PDF is prepared
    When the <actor> uploads a "maximum" results document
    Then the results upload returns <status> and the current document is correct

    Examples:
      | actor           | status |
      | other organiser | 403    |
      | visitor         | 401    |

  Scenario: Completion requires one shared PDF and publishes it with all Team Results
    Given a published document Edition with two participating Teams after start
    And both Team Results are prepared
    When the document owner requests Edition status "completed"
    Then completion is denied and the prepared results are unchanged
    When the owner uploads a "mismatch" results document
    Then the results upload returns 201 and the current document is correct
    When the visitor requests the results PDF
    Then the document response is a 404 error
    When the other organiser requests the results PDF
    Then the document response is a 404 error
    When the owner requests the results PDF
    Then the current results PDF is downloaded privately
    When the document owner requests Edition status "completed"
    Then the Edition is completed
    And the visitor reads all Team Results with the one shared document
    When the visitor requests the results PDF
    Then the current results PDF is downloaded publicly
    When the owner uploads a "maximum" results document
    Then the results upload returns 409 and the current document is correct
    When the owner uploads a "maximum" setup document
    Then the setup upload returns 409 and the current document is correct

  Scenario: Cancellation does not expose or permit replacement of prepared results
    Given a published document Edition with two participating Teams after start
    And a shared results PDF is prepared
    When the document owner requests Edition status "cancelled"
    Then the Edition is cancelled
    When the visitor requests the results PDF
    Then the document response is a 404 error
    When the visitor requests the setup PDF
    Then the current setup PDF is downloaded publicly
    When the owner uploads a "maximum" results document
    Then the results upload returns 409 and the current document is correct
    When the owner uploads a "maximum" setup document
    Then the setup upload returns 409 and the current document is correct

  Scenario Outline: Results PDF writes require the scheduled start to have strictly passed
    Given a published document Edition with two participating Teams <boundary>
    When the owner uploads a "maximum" results document
    Then the results upload returns <status> and the current document is correct

    Examples:
      | boundary     | status |
      | before start | 409    |
      | at start     | 409    |
      | after start  | 201    |
