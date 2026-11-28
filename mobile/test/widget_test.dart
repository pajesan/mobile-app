import 'package:campus_maintenance/utils/labels.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('labels make API enum values readable', () {
    expect(displayLabel('under_review'), 'Under Review');
  });
}
