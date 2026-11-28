import 'package:campus_maintenance/screens/home.dart';
import 'package:campus_maintenance/services/api.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

class DemoApi extends Api {
  DemoApi() {
    user = {'id': 1, 'username': 'demo_student', 'role': 'requester'};
  }

  @override
  Future<List<Json>> pages(String path) async {
    if (path == 'notifications/') return [];
    return [
      {
        'id': 1,
        'number': 'CM-1',
        'description': 'Broken faucet',
        'status': 'submitted',
        'building_name': 'Orchid Hall',
        'room_number': '101',
        'priority': 'medium',
      },
      {
        'id': 2,
        'number': 'CM-2',
        'description': 'Repaired desk',
        'status': 'completed',
        'building_name': 'Orchid Hall',
        'room_number': '101',
        'priority': 'low',
      },
    ];
  }
}

void main() {
  testWidgets(
    'requester distinguishes active requests from completed history',
    (tester) async {
      final api = DemoApi();
      addTearDown(api.dispose);
      await tester.pumpWidget(MaterialApp(home: Home(api)));
      await tester.pumpAndSettle();
      expect(find.text('Broken faucet'), findsOneWidget);
      expect(find.text('Repaired desk'), findsNothing);
      expect(find.text('Report problem'), findsOneWidget);

      await tester.tap(find.text('History'));
      await tester.pumpAndSettle();
      expect(find.text('Repaired desk'), findsOneWidget);
      expect(find.text('Broken faucet'), findsNothing);

      await tester.tap(find.text('Alerts'));
      await tester.pumpAndSettle();
      expect(find.text('No notifications.'), findsOneWidget);
    },
  );
}
