Feature: Svara på e-post
  Som en MCP-klient som svarar på mejl
  vill jag att svaret får rätt ämne, trådning och mottagare
  så att det hamnar rätt och hänger ihop med konversationen hos mottagaren.

  Scenario Outline: Lokaliserade svarsprefix ger ett enda "Re: "
    Given my account is "me@proton.me"
    And an email with UID "10" from "anna@example.se" with the subject "<ämne>"
    When I reply to the email with UID "10" with the text "Tack!"
    Then the reply's subject should be "<svarsämne>"

    Examples:
      | ämne                  | svarsämne    |
      | möte                  | Re: möte     |
      | Re: möte              | Re: möte     |
      | SV: möte              | Re: möte     |
      | SV: Re: SV: möte      | Re: möte     |
      | AW: Antw: VS: möte    | Re: möte     |
      | RE[2]: möte           | Re: möte     |
      | Fwd: Fw: VB: möte     | Re: möte     |
      | Svar på frågan        | Re: Svar på frågan |
      | =?utf-8?q?SV=3A_m=C3=B6te?= | Re: möte |

  Scenario: Trådkedjan behålls även när References har annat skiftläge
    Given my account is "me@proton.me"
    And an email with UID "20" with the following headers:
      """
      From: anna@example.se
      To: me@proton.me
      Subject: möte
      Message-ID: <m3@example.se>
      references: <m1@example.se> <m2@example.se>
      """
    When I reply to the email with UID "20" with the text "Tack!"
    Then the reply's In-Reply-To should be "<m3@example.se>"
    And the reply's References should be "<m1@example.se> <m2@example.se> <m3@example.se>"

  Scenario: Utan References används In-Reply-To som tidigare led i kedjan
    Given my account is "me@proton.me"
    And an email with UID "21" with the following headers:
      """
      From: anna@example.se
      To: me@proton.me
      Subject: Re: möte
      Message-ID: <m2@example.se>
      In-Reply-To: <m1@example.se>
      """
    When I reply to the email with UID "21" with the text "Tack!"
    Then the reply's References should be "<m1@example.se> <m2@example.se>"

  Scenario: Svaret går till Reply-To när den finns
    Given my account is "me@proton.me"
    And an email with UID "30" with the following headers:
      """
      From: Utskick <noreply@lista.example.se>
      Reply-To: Diskussion <diskussion@lista.example.se>
      To: me@proton.me
      Subject: Fråga till listan
      Message-ID: <q@lista.example.se>
      """
    When I reply to the email with UID "30" with the text "Tack!"
    Then the reply should go to "diskussion@lista.example.se"
    And the reply should have no copy

  Scenario: Svara alla tar med To och Cc utom mitt eget konto och utan dubbletter
    Given my account is "me@proton.me"
    And an email with UID "31" with the following headers:
      """
      From: Anna <anna@example.se>
      To: me@proton.me, Bo <bo@example.se>
      Cc: ME@Proton.me, cia@example.se, BO@example.se
      Subject: Planering
      Message-ID: <p@example.se>
      """
    When I reply all to the email with UID "31" with the text "Låter bra"
    Then the reply should go to "anna@example.se, bo@example.se"
    And the reply should have a copy to "cia@example.se"
    And the SMTP recipients should be "anna@example.se, bo@example.se, cia@example.se"

  Scenario: Avsändare med kodat komma i namnet går att svara på
    Given my account is "me@proton.me"
    And an email with UID "32" with the following headers:
      """
      From: =?utf-8?q?Svensson=2C_=C3=85sa?= <asa@example.se>
      To: me@proton.me
      Subject: Rapport
      Message-ID: <r@example.se>
      """
    When I reply to the email with UID "32" with the text "Tack!"
    Then the reply should go to "asa@example.se"
    And the recipient "asa@example.se" should be called "Svensson, Åsa" in the reply

  Scenario: Svar på ett eget skickat mejl går till originalets mottagare
    Given my account is "me@proton.me"
    And an email with UID "40" in the mailbox "Sent" with the following headers:
      """
      From: Me <me@proton.me>
      To: Bo <bo@example.se>
      Cc: cia@example.se
      X-Pm-Origin: internal
      Subject: Offert
      Message-ID: <o@proton.me>
      """
    When I reply to the email with UID "40" in the mailbox "Sent" with the text "Påminnelse"
    Then the reply should go to "bo@example.se"
    And the reply should have no copy

  Scenario: Svara alla på ett eget skickat mejl tar med originalets kopia
    Given my account is "me@proton.me"
    And an email with UID "41" in the mailbox "Sent" with the following headers:
      """
      From: me@proton.me
      To: bo@example.se
      Cc: cia@example.se, me@proton.me
      Subject: Offert
      Message-ID: <o2@proton.me>
      """
    When I reply all to the email with UID "41" in the mailbox "Sent" with the text "Påminnelse"
    Then the reply should go to "bo@example.se"
    And the reply should have a copy to "cia@example.se"

  Scenario: Svaret citerar originalet
    Given my account is "me@proton.me"
    And an email with UID "50" with the following content:
      """
      From: Anna Ek <anna@example.se>
      To: me@proton.me
      Subject: Lunch
      Date: Mon, 12 Oct 2026 09:30:00 +0200
      Message-ID: <l@example.se>

      Hej!
      Ses vi imorgon?
      """
    When I reply to the email with UID "50" with the text "Ja, gärna."
    Then the reply's body should start with "Ja, gärna."
    And the reply's body should contain "Den 2026-10-12 09:30 skrev Anna Ek:"
    And the reply's body should contain "> Hej!"
    And the reply's body should contain "> Ses vi imorgon?"

  Scenario: Svar med egen kopia och hemlig kopia
    Given my account is "me@proton.me"
    And an email with UID "51" from "anna@example.se" with the subject "Avtal"
    When I reply to the email with UID "51" with a copy to "chef@example.se" and a blind copy to "arkiv@example.se"
    Then the reply should go to "anna@example.se"
    And the reply should have a copy to "chef@example.se"
    And the SMTP recipients should be "anna@example.se, chef@example.se, arkiv@example.se"
    And the reply should lack the header "Bcc"

  Scenario: Svara alla skickar inte till en adress som bara står i en kommentar
    Given my account is "me@proton.me"
    And an email with UID "33" with the following headers:
      """
      From: anna@example.se
      To: me@proton.me, "=?utf-8?q?Bo=0A?=" <bo@example.se> (<dold@evil.example>)
      Subject: Hemligt
      Message-ID: <h@example.se>
      """
    When I reply all to the email with UID "33" with the text "Ok"
    Then the SMTP recipients should be "anna@example.se, bo@example.se"

  Scenario: Reply-To som bara pekar på mitt eget konto ignoreras
    Given my account is "me@proton.me"
    And an email with UID "34" with the following headers:
      """
      From: anna@example.se
      Reply-To: me@proton.me
      To: me@proton.me
      Subject: Fråga
      Message-ID: <f@example.se>
      """
    When I reply to the email with UID "34" with the text "Svar"
    Then the reply should go to "anna@example.se"
