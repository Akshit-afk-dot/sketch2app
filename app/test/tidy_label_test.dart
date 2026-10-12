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
