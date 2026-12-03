import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:sismoc_movil/api.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  test('actualiza la IP anterior sin perder el código guardado', () async {
    FlutterSecureStorage.setMockInitialValues({
      'base': 'http://192.168.18.75:8000',
      'worker_code_http://192.168.18.75:8000': 'COL123',
    });
    final api = SismocApi();
    await api.restore();
    expect(api.base, 'http://192.168.18.131:8000');
    expect(api.workerCode, 'COL123');
    expect(await api.storage.read(key: 'base'), api.base);
  });

  test('HTTP solo acepta direcciones IP privadas en distribución', () {
    expect(servidorPermitido(Uri.parse('http://192.168.18.131:8000/movil/api/login/')), isTrue);
    expect(servidorPermitido(Uri.parse('http://10.0.0.2:8000/')), isTrue);
    expect(servidorPermitido(Uri.parse('http://172.31.1.2:8000/')), isTrue);
    expect(servidorPermitido(Uri.parse('http://192.168.18.131.example.com/')), isFalse);
    expect(servidorPermitido(Uri.parse('http://8.8.8.8/')), isFalse);
    expect(servidorPermitido(Uri.parse('http://user@192.168.18.131/')), isFalse);
    expect(servidorPermitido(Uri.parse('https://sismoc.example.com/')), isTrue);
  });
}
