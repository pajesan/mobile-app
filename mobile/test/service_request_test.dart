import 'package:campus_maintenance/models/service_request.dart';
import 'package:campus_maintenance/utils/labels.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('request status and location follow the API payload', () {
    final request = ServiceRequest({
      'id': 3,
      'number': 'CM-123',
      'status': 'in_progress',
      'description': 'Leaking sink',
      'building_name': 'Orchid Hall',
      'room_number': '101',
    });
    expect(request.id, 3);
    expect(request.location, 'Orchid Hall · 101');
    expect(request.archived, isFalse);
    expect(displayLabel(request.status), 'In Progress');
    expect(const ServiceRequest({'status': 'closed'}).archived, isTrue);
  });
}
