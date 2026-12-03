import 'package:flutter_test/flutter_test.dart';
import 'package:sismoc_movil/main.dart';

void main() {
  test('Inicio solo incluye viajes no cerrados de hoy o posteriores', () {
    const hoy = '2026-12-02';
    expect(viajePendienteInicio({'fecha': '2026-12-01', 'estado': 'PROGRAMADO'}, hoy), isFalse);
    expect(viajePendienteInicio({'fecha': hoy, 'estado': 'FINALIZADO'}, hoy), isFalse);
    expect(viajePendienteInicio({'fecha': hoy, 'estado': 'CANCELADO'}, hoy), isFalse);
    expect(viajePendienteInicio({'fecha': hoy, 'estado': 'PROGRAMADO'}, hoy), isTrue);
    expect(viajePendienteInicio({'fecha': '2026-12-03', 'estado': 'EN_CURSO'}, hoy), isTrue);
  });
}
