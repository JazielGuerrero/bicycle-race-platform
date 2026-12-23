Feature: Organiser and Team Lead account access
  Users register with exactly one role and can sign in immediately.

  Scenario Outline: Registration immediately enables sign-in for either role
    Given a new fictional "<role>" account
    When the visitor registers with the account details
    Then the response contains the registered user
    And the visitor has no authenticated session
    When the visitor signs in with the account credentials
    Then the response establishes a session for that user
    When the visitor reads their current session
    Then the response contains the current user

    Examples:
      | role      |
      | organiser |
      | team_lead |

  Scenario Outline: Registration rejects missing or invalid account inputs
    Given a new fictional "organiser" account
    When the visitor registers with "<field>" changed to '<value>'
    Then the API rejects the request with 422
    And the visitor has no authenticated session
    When the visitor registers with the account details
    Then the response contains the registered user

    Examples:
      | field    | value                      |
      | name     | missing                    |
      | email    | missing                    |
      | password | missing                    |
      | role     | missing                    |
      | name     | "   "                      |
      | email    | "invalid-email"            |
      | password | ""                         |
      | role     | "rider"                    |
      | role     | null                       |
      | role     | ["organiser", "team_lead"] |
      | roles    | ["organiser", "team_lead"] |

  Scenario: Duplicate email is rejected after normalization
    Given an independently registered "organiser" account
    When another visitor registers a Team Lead using the same email with different case and whitespace
    Then the API rejects the request with 409
    And the original account can still sign in with its original role and password

  Scenario Outline: Valid normalized credentials establish the single account role
    Given an independently registered "<role>" account
    When the visitor signs in with different email case and whitespace
    Then the response establishes a session for that user
    When the visitor reads their current session
    Then the response contains the current user

    Examples:
      | role      |
      | organiser |
      | team_lead |

  Scenario: Invalid credentials produce a generic denial
    Given an independently registered "team_lead" account
    When the visitor signs in with an incorrect password
    Then the API rejects the request with 401
    When the visitor signs in with an unknown email
    Then the API rejects the request with 401
    And both credential errors are identical
    And the visitor has no authenticated session
    When the visitor signs in with the account credentials
    Then the response establishes a session for that user

  Scenario: A visitor without a session cannot read the current user
    Given an anonymous visitor
    When the visitor reads their current session
    Then the API rejects the request with 401

  Scenario: A visitor presenting an invalid session cannot read the current user
    Given an anonymous visitor with an invalid session cookie
    When the visitor reads their current session
    Then the API rejects the request with 401

  # Provide -D expired_session_cookie=<cookie> using a test-only fixture for an
  # existing isolated account. Its original signature/seal must remain valid
  # and its JWT expiry must precede the target backend's clock.
  Scenario: An expired session cannot be used to read the current user
    Given an anonymous visitor with an independently provisioned expired session cookie
    When the visitor reads their current session
    Then the API rejects the request with 401

  Scenario: Signing out clears the session cookie
    Given an independently signed-in "organiser" account
    When the visitor signs out
    Then the response clears the session cookie with no content
    When the visitor reads their current session
    Then the API rejects the request with 401

  Scenario Outline: Protected profile creation requires authentication and the correct role
    Given an independent signed-in "<owner>" with a baseline "<resource>" profile
    And an independent "<actor>" visitor
    When the visitor attempts to create a "<resource>" profile
    Then the API rejects the request with <status>
    And the authorized owner's "<resource>" collection is unchanged

    Examples:
      | owner     | actor     | resource   | status |
      | organiser | anonymous | organisers | 401    |
      | organiser | team_lead | organisers | 403    |
      | team_lead | anonymous | teams      | 401    |
      | team_lead | organiser | teams      | 403    |
      | team_lead | anonymous | riders     | 401    |
      | team_lead | organiser | riders     | 403    |

  Scenario: The eleventh failed sign-in within the rolling window is throttled
    Given an independently registered "team_lead" account
    When the visitor submits ten incorrect passwords within 60 seconds
    Then each failed attempt returns the same generic 401
    When the visitor submits another incorrect password within the same window using a differently normalized email
    Then the API rejects the request with 429
    And the visitor has no authenticated session
    When the visitor signs in with correct credentials after the rolling window has elapsed
    Then the response establishes a session for that user
