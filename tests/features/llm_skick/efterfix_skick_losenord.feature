Feature: The Bridge password is masked in errors even in a rewritten or truncated form
  As a user who lets an LLM read the error messages
  I want the Bridge password never to show in an error
  even if it appears URL-encoded, with collapsed spaces or truncated.

  Scenario Outline: The password is masked in the error to the model
    Given the Bridge password is "<lösenord>"
    When a tool gets a connection error whose text contains the password <form>
    Then the error to the model should not contain any part of the password

    Examples:
      | lösenord                  | form                                 |
      | hemligt  lösen/ord+1      | URL-kodat                            |
      | hemligt  lösen/ord+1      | med hopslagna blanksteg              |
      | hemligt-losenord-123      | sist i en text som kapas mitt i det  |
