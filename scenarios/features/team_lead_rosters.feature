Feature: Team Lead ownership and roster maintenance

  Scenario: Create teams and riders using names alone
    Given Team Lead Jane Doe has signed in as jane
    When jane creates a team named "Blue Heron Cycling" as team
    Then the created profile is team
    When jane creates a rider named "Morgan Reed" as rider
    Then the created profile is rider
    And jane's teams are team
    And jane's riders are rider
    And jane can read team
    And jane can read rider

  Scenario Outline: Maintain an owned named profile
    Given Team Lead Jane Doe has signed in as jane
    And jane owns a <kind> named "Willow" as profile
    When jane PATCHes /<collection>/{profile} with {"name":"Cedar"}
    Then the profile profile has been renamed to "Cedar"
    And jane can read profile
    And jane's <collection> are profile

    Examples:
      | kind  | collection |
      | team  | teams      |
      | rider | riders     |

  Scenario Outline: Reject invalid profile names and preserve owned records
    Given Team Lead Jane Doe has signed in as jane
    And jane owns a <kind> named "Willow" as profile
    When jane POSTs /<collection> with <payload>
    Then the API rejects the request with 422
    And jane's <collection> are profile
    When jane PATCHes /<collection>/{profile} with <payload>
    Then the API rejects the request with 422
    And jane can read profile
    And jane's <collection> are profile

    Examples:
      | kind  | collection | payload          |
      | team  | teams      | {"name":""}      |
      | team  | teams      | {"name":"   "}   |
      | team  | teams      | {}               |
      | rider | riders     | {"name":""}      |
      | rider | riders     | {"name":"   "}   |
      | rider | riders     | {}               |

  Scenario Outline: Missing resources cannot be read or renamed
    Given Team Lead Jane Doe has signed in as jane
    And a fresh unused identifier as missing
    When jane GETs /<collection>/{missing}
    Then the API rejects the request with 404
    When jane PATCHes /<collection>/{missing} with {"name":"Cedar"}
    Then the API rejects the request with 404
    And jane's <collection> are empty

    Examples:
      | collection |
      | teams      |
      | riders     |

  Scenario Outline: Role and authentication restrict profile operations
    Given Team Lead Jane Doe has signed in as jane
    And Organiser John Doe has signed in as john
    And jane owns a <kind> named "Willow" as profile
    When <actor> POSTs /<collection> with {"name":"Cedar"}
    Then the API rejects the request with <status>
    When <actor> GETs /me/<collection>
    Then the API rejects the request with <status>
    When <actor> GETs /<collection>/{profile}
    Then the API rejects the request with <status>
    When <actor> PATCHes /<collection>/{profile} with {"name":"Cedar"}
    Then the API rejects the request with <status>
    And jane can read profile
    And jane's <collection> are profile

    Examples:
      | kind  | collection | actor     | status |
      | team  | teams      | john      | 403    |
      | rider | riders     | john      | 403    |
      | team  | teams      | anonymous | 401    |
      | rider | riders     | anonymous | 401    |

  Scenario: The same owned rider can join two teams and association is idempotent
    Given Team Lead Jane Doe has signed in as jane
    And jane owns a team named "Willow Cycling" as willow
    And jane owns a team named "Cedar Cycling" as cedar
    And jane owns a rider named "Morgan Reed" as rider
    When jane PUTs /teams/{willow}/roster-memberships/{rider}
    Then the association returns rider with 201
    When jane PUTs /teams/{willow}/roster-memberships/{rider}
    Then the association returns rider with 200
    When jane PUTs /teams/{cedar}/roster-memberships/{rider}
    Then the association returns rider with 201
    And jane's roster for willow is rider
    And jane's roster for cedar is rider
    And jane's riders are rider
    And jane's teams are willow, cedar

  Scenario: Other leads cannot inspect or alter owned profiles or reuse an owned rider
    Given Team Lead Jane Doe has signed in as jane
    And Team Lead Alex Rivera has signed in as alex
    And jane owns a team named "Cedar Cycling" as cedar
    And jane owns a rider named "Morgan Reed" as morgan
    And jane has associated morgan with cedar
    And alex owns a team named "Willow Cycling" as willow
    And alex owns a rider named "Taylor Lane" as taylor
    When alex GETs /riders/{morgan}
    Then the API rejects the request with 403
    When alex PATCHes /riders/{morgan} with {"name":"Changed"}
    Then the API rejects the request with 403
    When alex GETs /teams/{cedar}
    Then the API rejects the request with 403
    When alex PATCHes /teams/{cedar} with {"name":"Changed"}
    Then the API rejects the request with 403
    When alex PUTs /teams/{willow}/roster-memberships/{morgan}
    Then the API rejects the request with 403
    When alex PUTs /teams/{cedar}/roster-memberships/{taylor}
    Then the API rejects the request with 403
    When alex GETs /teams/{cedar}/roster-memberships
    Then the API rejects the request with 403
    And jane can read morgan
    And jane can read cedar
    And jane's roster for cedar is morgan
    And alex's roster for willow is empty
    And jane's teams are cedar
    And jane's riders are morgan
    And alex's teams are willow
    And alex's riders are taylor

  Scenario: Roster operations enforce role, session and missing identifiers
    Given Team Lead Jane Doe has signed in as jane
    And Organiser John Doe has signed in as john
    And jane owns a team named "Cedar Cycling" as cedar
    And jane owns a rider named "Morgan Reed" as morgan
    And a fresh unused identifier as missing
    When john PUTs /teams/{cedar}/roster-memberships/{morgan}
    Then the API rejects the request with 403
    When john GETs /teams/{cedar}/roster-memberships
    Then the API rejects the request with 403
    When anonymous PUTs /teams/{cedar}/roster-memberships/{morgan}
    Then the API rejects the request with 401
    When anonymous GETs /teams/{cedar}/roster-memberships
    Then the API rejects the request with 401
    When jane PUTs /teams/{cedar}/roster-memberships/{missing}
    Then the API rejects the request with 404
    When jane PUTs /teams/{missing}/roster-memberships/{morgan}
    Then the API rejects the request with 404
    When jane GETs /teams/{missing}/roster-memberships
    Then the API rejects the request with 404
    And jane's roster for cedar is empty
    And jane's riders are morgan
    And jane's teams are cedar

  Scenario: Identical rider profiles created by different leads remain separate
    Given Team Lead Jane Doe has signed in as jane
    And Team Lead Alex Rivera has signed in as alex
    When jane creates a rider named "Morgan Reed" as first
    Then the created profile is first
    When alex creates a rider named "Morgan Reed" as second
    Then the created profile is second
    And first and second have distinct identifiers
    And jane's riders are first
    And alex's riders are second
    When jane PATCHes /riders/{first} with {"name":"Morgan Hale"}
    Then the profile first has been renamed to "Morgan Hale"
    And jane can read first
    And alex can read second

  Scenario: Changing edition selection leaves the entire roster intact
    Given Team Lead Jane Doe has signed in as jane
    And a planned edition with open registration as edition
    And jane owns a team named "Cedar Cycling" as cedar
    And jane owns a rider named "Taylor Lane" as taylor
    And jane owns a rider named "Morgan Reed" as morgan
    And jane owns a rider named "Avery Cole" as avery
    And jane has associated taylor with cedar
    And jane has associated morgan with cedar
    And jane has associated avery with cedar
    When jane registers cedar in edition selecting taylor, morgan
    Then the entry is created as entry with selection morgan, taylor
    And jane can read entry with selection morgan, taylor
    And jane's roster for cedar is taylor, morgan, avery
    When jane replaces entry's selection with avery
    Then the entry entry is returned with selection avery
    And jane can read entry with selection avery
    And jane's roster for cedar is taylor, morgan, avery
    And jane's riders are taylor, morgan, avery
    When jane PATCHes /riders/{avery} with {"name":"Avery Hill"}
    Then the profile avery has been renamed to "Avery Hill"
    And jane can read entry with selection avery
    And jane's roster for cedar is taylor, morgan, avery
    When jane PATCHes /teams/{cedar} with {"name":"Cedar Racing"}
    Then the profile cedar has been renamed to "Cedar Racing"
    And jane can read entry with selection avery
    And jane's roster for cedar is taylor, morgan, avery

  Scenario: A lead cannot use another lead's rider in an edition selection
    Given Team Lead Jane Doe has signed in as jane
    And Team Lead Alex Rivera has signed in as alex
    And a planned edition with open registration as edition
    And jane owns a team named "Cedar Cycling" as cedar
    And jane owns a rider named "Morgan Reed" as morgan
    And jane has associated morgan with cedar
    And alex owns a team named "Willow Cycling" as willow
    And alex owns a rider named "Taylor Lane" as taylor
    And alex has associated taylor with willow
    When alex registers cedar in edition selecting morgan
    Then the API rejects the request with 403
    And alex's entries are empty
    And jane's entries are empty
    When alex registers willow in edition selecting morgan
    Then the API rejects the request with 422
    And alex's entries are empty
    And alex's roster for willow is taylor
    When alex registers willow in edition selecting taylor
    Then the entry is created as entry with selection taylor
    When alex replaces entry's selection with morgan
    Then the API rejects the request with 422
    And alex can read entry with selection taylor
    And alex's roster for willow is taylor
    When jane replaces entry's selection with morgan
    Then the API rejects the request with 403
    And alex can read entry with selection taylor
    And jane's roster for cedar is morgan
    And jane's riders are morgan
    And alex's riders are taylor
