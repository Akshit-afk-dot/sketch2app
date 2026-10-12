import 'package:flutter_test/flutter_test.dart';
import 'package:sketch2app/handwriting/handwriting.dart';

void main() {
  test('capital-letter misreads become I, then sentence case', () {
    // Exactly what OCR returned for the photographed login sketch.
    expect(tidyLabel('EMA|L'), 'Email');
    expect(tidyLabel('PASSWORD'), 'Password');
    expect(tidyLabel('SIGN (N'), 'Sign in');
    expect(tidyLabel('EMAlL'), 'Email');
    expect(tidyLabel('L!ST'), 'List');
  });

  test(
    'capitals OCR read in lower case (same shape) still count as capitals',
    () {
      // OCR of the photographed BUY NOW button.
      expect(tidyLabel('BUy No'), 'Buy no');
      expect(tidyLabel('SALE!|'), 'Sale!');
      expect(tidyLabel('You'), 'You', reason: 'one capital: a normal word');
      expect(tidyLabel('Show more'), 'Show more');
      expect(tidyLabel('Sync now'), 'Sync now');
    },
  );

  test('a box side read as a bar or bracket at either end is dropped', () {
    // OCR of the photographed SALE! button: the button's left side came first.
    expect(tidyLabel('|SALE!'), 'Sale!');
    expect(tidyLabel('[ BUY NOW |'), 'Buy now');
    expect(tidyLabel('(LOG IN'), 'Log in');
    expect(tidyLabel('SIGN (N'), 'Sign in', reason: 'not at an end: an I');
    expect(tidyLabel('|'), '|');
  });

  test('ordinary text, acronyms, list marks and real brackets are kept', () {
    expect(tidyLabel('Sign in'), 'Sign in');
    expect(tidyLabel('Forgot password?'), 'Forgot password?');
    expect(tidyLabel('OK'), 'OK');
    expect(tidyLabel('PIN'), 'PIN');
    expect(tidyLabel('X5'), 'X5');
    expect(tidyLabel('x10'), 'x10');
    expect(tidyLabel('NAME (OPTIONAL)'), 'Name (optional)');
    expect(tidyLabel('HELLO!'), 'Hello!');
    expect(tidyLabel('Total: 120'), 'Total: 120');
  });
}
