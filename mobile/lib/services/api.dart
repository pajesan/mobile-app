import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;
import 'package:image_picker/image_picker.dart';

typedef Json = Map<String, dynamic>;

class ApiFailure implements Exception {
  const ApiFailure(this.message);
  final String message;
  @override
  String toString() => message;
}

class Api extends ChangeNotifier {
  static const base = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'https://mobile-app-five-alpha.vercel.app/api/',
  );
  static const storage = FlutterSecureStorage();
  final http.Client client = http.Client();
  String? token;
  Json? user;
  bool restoring = true;

  bool get technician => user?['role'] == 'technician';
  Map<String, String> get headers => {
    'Accept': 'application/json',
    if (token != null) 'Authorization': 'Token $token',
  };

  Uri uri(String path) {
    final root = Uri.parse(base.endsWith('/') ? base : '$base/');
    final resolved = root.resolve(path);
    if (resolved.origin != root.origin) {
      throw const ApiFailure('Unexpected server address.');
    }
    return resolved;
  }

  Future<dynamic> send(
    String method,
    String path, {
    Json? data,
    XFile? photo,
    bool authenticated = true,
  }) async {
    try {
      final address = uri(path);
      final http.BaseRequest request;
      if (photo != null) {
        final multipart = http.MultipartRequest(method, address);
        multipart.fields.addAll(
          data?.map((key, value) => MapEntry(key, '$value')) ?? {},
        );
        multipart.files.add(
          await http.MultipartFile.fromPath('photo', photo.path),
        );
        request = multipart;
      } else {
        final plain = http.Request(method, address);
        if (data != null) {
          plain.headers['Content-Type'] = 'application/json';
          plain.body = jsonEncode(data);
        }
        request = plain;
      }
      request.headers.addAll(
        authenticated ? headers : {'Accept': 'application/json'},
      );
      final response = await (() async {
        return http.Response.fromStream(await client.send(request));
      })().timeout(const Duration(seconds: 25));
      if (response.statusCode == 401 && authenticated) await clear();
      dynamic body;
      if (response.bodyBytes.isNotEmpty &&
          (response.headers['content-type'] ?? '').contains('json')) {
        body = jsonDecode(utf8.decode(response.bodyBytes));
      }
      if (response.statusCode >= 400) {
        final message = body is Map
            ? body['detail']?.toString() ??
                  body.entries
                      .map((entry) => '${entry.key}: ${entry.value}')
                      .join('\n')
            : 'The server returned HTTP ${response.statusCode}.';
        throw ApiFailure(message);
      }
      return body;
    } on ApiFailure {
      rethrow;
    } catch (_) {
      throw const ApiFailure(
        'Could not reach Campus Facilities. Check your connection and try again.',
      );
    }
  }

  Future<List<Json>> pages(String path) async {
    final results = <Json>[];
    String? page = path;
    while (page != null) {
      final body = await send('GET', page) as Json;
      results.addAll((body['results'] as List).cast<Json>());
      page = body['next'] as String?;
    }
    return results;
  }

  Future<void> restore() async {
    try {
      token = await storage.read(key: 'maintenance_token');
      if (token != null) user = await send('GET', 'profile/') as Json;
    } on ApiFailure {
      // A connection failure leaves the saved token available for a later launch.
    } finally {
      restoring = false;
      notifyListeners();
    }
  }

  Future<void> signIn(String username, String password) async {
    final result =
        await send(
              'POST',
              'auth/login/',
              data: {'username': username, 'password': password},
              authenticated: false,
            )
            as Json;
    final profile = result['user'] as Json;
    if (!['requester', 'technician'].contains(profile['role'])) {
      throw const ApiFailure(
        'Use the web administration portal for this account.',
      );
    }
    final key = result['token'] as String;
    await storage.write(key: 'maintenance_token', value: key);
    token = key;
    user = profile;
    notifyListeners();
  }

  Future<void> updateProfile(Json data) async {
    user = await send('PATCH', 'profile/', data: data) as Json;
    notifyListeners();
  }

  Future<void> clear() async {
    token = null;
    user = null;
    notifyListeners();
    await storage.delete(key: 'maintenance_token');
  }

  Future<void> signOut() async {
    try {
      await send('POST', 'auth/logout/');
    } finally {
      await clear();
    }
  }

  @override
  void dispose() {
    client.close();
    super.dispose();
  }
}
