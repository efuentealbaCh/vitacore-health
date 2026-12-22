# ADR-0006: Cifrado de campos en la aplicación y gestión de claves con KMS

- Estado: Aceptado (aprobado por el usuario el 2026-12-21); proveedor de KMS pendiente
- Fecha: 2026-12-20 (revisado el mismo día para microservicios: puntos 3, 4 y 7 de la decisión)
- Detalle: [campos sensibles y claves](../arquitectura/datos-sensibles.md)

## Contexto
La idea del proyecto exige cifrar en base de datos los campos sensibles. Toda la información de la ficha clínica es dato sensible (Ley 20.584, art. 12), y la Ley 21.719 menciona expresamente «la seudonimización y el cifrado de datos personales» entre las medidas de seguridad (art. 14 quinquies, texto que entra en vigencia el 2027-10-15). El cifrado del disco o del servicio gestionado protege ante el robo de medios, pero no ante quien lee la base, un respaldo o un volcado con credenciales válidas.

## Decisión
1. **Cifrado en la aplicación, por campo**, con AEAD AES-256-GCM, mediante **Google Tink** (Java). El texto cifrado se guarda en columnas `bytea`. El prefijo de Tink identifica la clave, lo que permite rotar sin migrar en el momento.
2. **Datos asociados (AAD)** = `esquema.tabla.columna:id_fila`: un texto cifrado copiado a otra fila o columna no se descifra.
3. **Juegos de claves separados por propósito y por servicio** ([ADR-0009](0009-microservicios-y-fronteras.md)). Cada servicio recibe solo los suyos:

   | Juego de claves | Uso | Servicio |
   | --- | --- | --- |
   | `identity-pii` | Identificación, contacto y datos personales | `identity` |
   | `blind-index` | HMAC-SHA256 para búsquedas exactas (RUN y otros documentos) | `identity` |
   | `appointment-note` | Motivo de la hora escrito por el paciente (solo si se aprueba recogerlo) | `scheduling` |
   | `clinical` | Contenido de la ficha | `clinicalrecord` |
   | `audit-integrity` | HMAC de las filas de auditoría y de los puntos de control | `audit` |

   Si se compromete una clave o un servicio, no quedan expuestas las demás categorías. En el diseño anterior, el motivo de la hora usaba `clinical`; ahora tiene su propio juego para que `scheduling` no pueda descifrar la ficha.
4. **Cifrado de sobre (envelope)**: cada juego de claves (las claves de datos, DEK) se guarda cifrado con una clave maestra (KEK) en un KMS. Al arrancar, cada servicio descifra sus juegos una vez con el KMS y los mantiene solo en memoria; no hay una llamada al KMS por operación. La identidad IAM de cada servicio solo puede descifrar con la KEK de sus juegos. El código común (`FieldCipher`, `BlindIndexer`) está en la librería `platform-crypto`.
5. **Búsqueda exacta mediante índice ciego**: `HMAC-SHA256(clave_blind_index, esquema.tabla:tipo_de_documento:valor_normalizado)` en una columna aparte con índice único. El contexto impide cruzar tablas o tipos de documento (cambio aprobado el 2026-12-22). Para el RUN se normaliza a dígitos y dígito verificador en mayúscula, sin puntos ni guion. No hay búsqueda por prefijo ni por similitud sobre campos cifrados.
6. **Contenido clínico como carga cifrada**: cada entrada de la ficha guarda su contenido (códigos, textos y valores) en una sola columna cifrada. En claro solo van los metadatos que no revelan salud (identificadores sustitutos, autor, fechas, tipo de entrada y estado). Las búsquedas clínicas siempre van acotadas a un paciente: se lee su ficha y se filtra en memoria.
7. **Claves por entorno**: local y CI usan juegos de claves de prueba en claro, solo con datos ficticios. Staging y producción usan un KMS gestionado con permisos IAM limitados a la identidad de cada servicio, y quien administra las claves no es quien administra las bases. La guarda falla cerrado: salvo con el perfil `local` o `test`, un servicio no arranca si detecta un juego de claves en claro o una clave de prueba publicada (cambio aprobado el 2026-12-22).
8. **Rotación**: la KEK rota de forma automática cada año en el KMS (solo se reenvuelve el juego de claves). La DEK rota cada año o ante un incidente: una clave primaria nueva cifra y las anteriores solo descifran hasta que un proceso de recifrado termina. La clave del índice ciego lleva versión y rota con un recálculo controlado.

## Alternativas consideradas
- **pgcrypto en PostgreSQL**: la clave viaja en el SQL y puede quedar en logs, en `pg_stat_statements` o en planes de consulta, y quien administra la base podría descifrar. Descartada.
- **Implementación propia con JCA (AES/GCM)**: sin dependencias nuevas, pero habría que resolver a mano la gestión de nonces, los identificadores de clave, la rotación y la integración con el KMS. El riesgo de error criptográfico es alto. Descartada.
- **Cifrado de sobre por fila con el KMS** (`KmsEnvelopeAead`): exige una llamada al KMS por cada cifrado. Con la latencia y el costo por operación no se justifica para este volumen. Descartada.
- **Cifrado determinista (AES-SIV) para buscar**: revela la igualdad entre filas igual que el índice ciego, pero acopla la búsqueda a la clave de cifrado. Se prefiere el HMAC con una clave separada.

## Consecuencias
- Dependencia nueva: Google Tink (`com.google.crypto.tink:tink` y su integración con el KMS elegido). Se justifica porque reduce el riesgo criptográfico frente a la implementación propia. La versión se fija al crear el build y no la verifiqué en este diseño.
- No se puede buscar por nombre ni ordenar por campos cifrados. La búsqueda de pacientes es por RUN exacto o por identificador interno; buscar por nombre requiere ✅requisitos y otro diseño ([pendientes](../pending.md)).
- La analítica sobre datos clínicos queda fuera del MVP; si se pide, se diseña con datos seudonimizados aparte.
- El proveedor de KMS depende de dónde se despliegue, y la región tiene implicancias de transferencia internacional (Ley 21.719, arts. 27 y 28). Pendiente de decisión del usuario.
