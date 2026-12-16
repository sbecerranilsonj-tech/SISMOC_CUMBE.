import 'dart:convert';
import 'dart:async';
import 'dart:io';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;
import 'package:uuid/uuid.dart';
import 'package:flutter/foundation.dart';

class ApiError implements Exception {
  final String message;
  final int status;
  ApiError(this.message, this.status);
  @override
  String toString() => message;
}

bool servidorPermitido(Uri uri, {bool desarrollo = false}) {
  if (uri.scheme == 'https') return true;
  if (uri.scheme != 'http') return false;
  if (desarrollo) return true;
  final ip = InternetAddress.tryParse(uri.host);
  if (ip == null || ip.type != InternetAddressType.IPv4 || uri.userInfo.isNotEmpty) {
    return false;
  }
  final bytes = ip.rawAddress;
  return bytes[0] == 10 ||
      (bytes[0] == 172 && bytes[1] >= 16 && bytes[1] <= 31) ||
      (bytes[0] == 192 && bytes[1] == 168);
}

class SismocApi {
  final storage = const FlutterSecureStorage();
  // La dirección del servidor es permanente: viene fijada al compilar
  // (--dart-define=API_BASE_URL=... para desarrollo) y restore() la impone
  // en cada inicio, ignorando cualquier valor guardado de versiones viejas.
  String base = const String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'https://sismoc-demo.vercel.app',
  );
  String token = '';
  String device = '';
  String workerCode = '';
  Map<String, dynamic> data = {};
  List<Map<String, dynamic>> pending = [];
  Future<void> restore() async {
    const anterior = 'http://192.168.18.75:8000';
    const localPrevio = 'http://192.168.18.131:8000';
    final guardado = await storage.read(key: 'base');
    // Permanente: manda la dirección compilada; lo guardado por versiones
    // anteriores (local Wi-Fi, emulador 10.0.2.2, etc.) se descarta.
    await storage.write(key: 'base', value: base);
    String? codigoGuardado;
    for (final candidata in [
      base,
      guardado,
      anterior,
      localPrevio,
      'http://10.0.2.2:8000',
      'http://127.0.0.1:8000',
    ]) {
      if (candidata == null) continue;
      codigoGuardado = await storage.read(key: 'worker_code_$candidata');
      if (codigoGuardado != null) break;
    }
    workerCode = codigoGuardado ?? '';
    token = await storage.read(key: 'token') ?? '';
    device = await storage.read(key: 'device') ?? const Uuid().v4();
    await storage.write(key: 'device', value: device);
    final cache = await storage.read(key: 'cache');
    if (cache != null) data = Map<String, dynamic>.from(jsonDecode(cache));
    final queue = await storage.read(key: 'queue');
    if (queue != null)
      pending = (jsonDecode(queue) as List)
          .map((e) => Map<String, dynamic>.from(e))
          .toList();
  }

  Future<Map<String, dynamic>> post(
    String action,
    Map<String, dynamic> body,
  ) async {
    final uri = Uri.parse('$base/movil/api/$action/');
    if (!servidorPermitido(uri, desarrollo: !kReleaseMode)) {
      throw ApiError('Use HTTPS o la dirección IP privada de su servidor Wi-Fi.', 400);
    }
    http.Response response;
    try {
      response = await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Authorization': 'Bearer $token',
            },
            body: jsonEncode(body),
          )
          .timeout(const Duration(seconds: 30));
    } on TimeoutException {
      throw ApiError(
          'SISMOC no respondió en $base. Compruebe el servidor y la conexión USB o Wi-Fi.',
          0);
    } on http.ClientException {
      throw ApiError(
          'No se puede conectar a $base. Si usa USB, active adb reverse y use http://127.0.0.1:8000.',
          0);
    }
    Map<String, dynamic> result;
    try {
      result = Map<String, dynamic>.from(
        jsonDecode(utf8.decode(response.bodyBytes)),
      );
    } catch (_) {
      throw ApiError(
        'El servidor devolvió una respuesta inválida (${response.statusCode}).',
        response.statusCode,
      );
    }
    if (result['ok'] != true)
      throw ApiError(
        result['error']?.toString() ?? 'Error del servidor.',
        response.statusCode,
      );
    return result;
  }

  Future<void> login(String code, String password, String activation) async {
    final result = await post(activation.isEmpty ? 'login' : 'activar', {
      'codigo': code,
      'password': password,
      'activacion': activation,
      'dispositivo': device,
    });
    token = result.remove('token') as String;
    await storage.write(key: 'base', value: base);
    await storage.write(key: 'token', value: token);
    workerCode = code;
    await storage.write(key: 'worker_code_$base', value: code);
    await save(result);
  }

  Future<Map<String, dynamic>> verifyActivation(String code) =>
      post('verificar_activacion', {'activacion': code, 'dispositivo': device});

  Future<void> finishActivation(
      String ticket, String password, String confirmation) async {
    final result = await post('establecer_password', {
      'ticket': ticket,
      'password': password,
      'confirmacion': confirmation,
      'dispositivo': device
    });
    workerCode = result['codigo'] as String;
    token = '';
    data = {};
    await storage.delete(key: 'token');
    await storage.delete(key: 'cache');
    await storage.write(key: 'base', value: base);
    await storage.write(key: 'worker_code_$base', value: workerCode);
  }

  Future<void> save(Map<String, dynamic> value) async {
    data = value;
    await storage.write(key: 'cache', value: jsonEncode(data));
  }

  Future<void> refresh() async => save(await post('inicio', {}));
  Future<Map<String, dynamic>> attendanceMonth(String month) =>
      post('asistencia_periodo', {'mes': month});
  Future<Map<String, dynamic>> routesMonth(String month) =>
      post('rutas_periodo', {'mes': month});
  Future<Map<String, dynamic>> panelAbordaje([String? mes]) =>
      post('panel_abordaje', {if (mes != null) 'mes': mes});
  Future<Map<String, dynamic>> attendanceDay(int journey) =>
      post('asistencia_dia', {'jornada': journey});
  Future<void> queue(String action, Map<String, dynamic> body) async {
    pending.add({
      'action': action,
      'body': body,
      'account': data['perfil']['codigo'],
      'error': '',
    });
    await persistQueue();
  }

  Future<void> persistQueue() async =>
      storage.write(key: 'queue', value: jsonEncode(pending));
  Future<void> sync() async {
    for (final item in List<Map<String, dynamic>>.from(pending)) {
      if (item['account'] != data['perfil']?['codigo']) continue;
      try {
        await post(item['action'], Map<String, dynamic>.from(item['body']));
        pending.remove(item);
      } on ApiError catch (e) {
        item['error'] = e.message;
        if (e.status == 401) break;
      } catch (_) {
        break;
      }
    }
    await persistQueue();
  }

  Future<void> logout() async {
    try {
      await post('logout', {});
    } finally {
      token = '';
      data = {};
      final all = await storage.readAll();
      for (final key in all.keys.where(
        (key) =>
            key == 'token' || key == 'cache' || key.startsWith('passengers_'),
      )) {
        await storage.delete(key: key);
      }
    }
  }
}
