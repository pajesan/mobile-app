import 'package:flutter/material.dart';
import 'screens/auth.dart';
import 'screens/home.dart';
import 'services/api.dart';

void main() => runApp(const CampusApp());

class CampusApp extends StatefulWidget {
  const CampusApp({super.key});
  @override
  State<CampusApp> createState() => _CampusAppState();
}

class _CampusAppState extends State<CampusApp> {
  final api = Api();

  @override
  void initState() {
    super.initState();
    api.restore();
  }

  @override
  void dispose() {
    api.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: api,
    builder: (context, child) => MaterialApp(
      key: ValueKey(api.user?['id']),
      title: 'Campus Facilities',
      theme: ThemeData(
        useMaterial3: true,
        colorSchemeSeed: const Color(0xff176451),
        inputDecorationTheme: const InputDecorationTheme(
          border: OutlineInputBorder(),
        ),
      ),
      home: api.restoring
          ? const Scaffold(
              body: Center(
                child: CircularProgressIndicator(
                  semanticsLabel: 'Restoring session',
                ),
              ),
            )
          : api.user == null
          ? SignIn(api)
          : Home(api),
    ),
  );
}
