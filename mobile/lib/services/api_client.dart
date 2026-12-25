import 'dart:convert';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

/// Shared REST API client talking to the exact same FastAPI backend as the web portals.
/// Override base URL with: flutter run --dart-define=API_BASE_URL=http://YOUR_IP:8000/api/v1
class ApiClient {
  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8000/api/v1',
  );

  static const _accessKey = 'dcc_access_token';
  static const _refreshKey = 'dcc_refresh_token';
  final FlutterSecureStorage _storage = const FlutterSecureStorage();

  Future<String?> getAccessToken() => _storage.read(key: _accessKey);

  Future<void> saveTokens(String access, String refresh) async {
    await _storage.write(key: _accessKey, value: access);
    await _storage.write(key: _refreshKey, value: refresh);
  }

  Future<void> clearTokens() async {
    await _storage.delete(key: _accessKey);
    await _storage.delete(key: _refreshKey);
  }

  Future<bool> _tryRefresh() async {
    final rt = await _storage.read(key: _refreshKey);
    if (rt == null) return false;
    final res = await http.post(
      Uri.parse('$baseUrl/auth/refresh'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'refresh_token': rt}),
    );
    if (res.statusCode == 200) {
      final data = jsonDecode(res.body) as Map<String, dynamic>;
      await saveTokens(data['access_token'] as String, data['refresh_token'] as String);
      return true;
    }
    await clearTokens();
    return false;
  }

  Future<dynamic> request(
    String method,
    String path, {
    Map<String, dynamic>? body,
    bool retry = true,
  }) async {
    final token = await getAccessToken();
    final headers = <String, String>{'Content-Type': 'application/json'};
    if (token != null) headers['Authorization'] = 'Bearer $token';

    final uri = Uri.parse('$baseUrl$path');
    late http.Response res;
    switch (method.toUpperCase()) {
      case 'POST':
        res = await http.post(uri, headers: headers, body: body != null ? jsonEncode(body) : null);
        break;
      case 'PUT':
        res = await http.put(uri, headers: headers, body: body != null ? jsonEncode(body) : null);
        break;
      case 'DELETE':
        res = await http.delete(uri, headers: headers);
        break;
      default:
        res = await http.get(uri, headers: headers);
    }

    if (res.statusCode == 401 && retry && !path.startsWith('/auth/')) {
      if (await _tryRefresh()) {
        return request(method, path, body: body, retry: false);
      }
    }

    if (res.statusCode >= 400) {
      String msg = 'Request failed (${res.statusCode})';
      try {
        final decoded = jsonDecode(res.body);
        if (decoded is Map && decoded['detail'] is String) {
          msg = decoded['detail'] as String;
        }
      } catch (_) {}
      throw Exception(msg);
    }
    if (res.body.isEmpty) return null;
    return jsonDecode(res.body);
  }
}
