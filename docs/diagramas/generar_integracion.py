#!/usr/bin/env python3
"""Genera integracion-claro.svg e integracion-oscuro.svg: python docs/diagramas/generar_integracion.py

Solo biblioteca estándar. Los logos están en logos.json (trazados de Simple Icons, CC0 1.0; las marcas
pertenecen a sus dueños). Al implementar una pieza, cambia su `done` a True y vuelve a generar.
"""
import io
import json
import os
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
with io.open(os.path.join(HERE, "logos.json"), encoding="utf-8") as source:
    LOGOS = json.load(source)

WIDTH, HEIGHT = 1600, 1060
THEMES = {
    "claro": dict(bg="#f7f8fa", card="#ffffff", border="#c9d1d9", group="#eef1f5", text="#1f2328",
                  muted="#57606a", done="#1a7f5a", pend="#8c6d1f", chip="#ffffff"),
    "oscuro": dict(bg="#0d1117", card="#161b22", border="#3d444d", group="#10151c", text="#e6edf3",
                   muted="#9198a1", done="#3fb98a", pend="#d4a72c", chip="#e6edf3"),
}


class Canvas:
    def __init__(self, theme):
        self.t = THEMES[theme]
        self.parts = []

    def add(self, markup):
        self.parts.append(markup)

    def rect(self, x, y, w, h, fill, stroke, dashed=False, radius=14):
        dash = ' stroke-dasharray="8 6"' if dashed else ""
        self.add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" stroke-width="1.6"%s/>'
                 % (x, y, w, h, radius, fill, stroke, dash))

    def text(self, x, y, value, size=14, color=None, weight=400, anchor="start"):
        self.add('<text x="%s" y="%s" font-size="%s" fill="%s" font-weight="%s" text-anchor="%s">%s</text>'
                 % (x, y, size, color or self.t["text"], weight, anchor, escape(value)))

    def logo(self, slug, x, y, size=36):
        """Logo sobre una ficha clara, para que los trazos oscuros se vean en los dos temas."""
        icon = LOGOS[slug]
        self.add('<rect x="%s" y="%s" width="%s" height="%s" rx="9" fill="%s"/>'
                 % (x - 5, y - 5, size + 10, size + 10, self.t["chip"]))
        self.add('<path transform="translate(%s %s) scale(%.4f)" fill="#%s" d="%s"/>'
                 % (x, y, size / 24.0, icon["hex"], icon["path"]))

    def card(self, x, y, w, h, logo, title, lines, done=True):
        self.rect(x, y, w, h, self.t["card"], self.t["done"] if done else self.t["pend"], dashed=not done)
        offset = 16
        if logo:
            self.logo(logo, x + 18, y + 18)
            offset = 72
        self.text(x + offset, y + 32, title, 17, weight=700)
        for index, line in enumerate(lines):
            self.text(x + offset, y + 54 + index * 18, line, 13, self.t["muted"])

    def edge(self, points, label=None, at=None, done=True, anchor="middle", both=False):
        color = self.t["done"] if done else self.t["pend"]
        dash = "" if done else ' stroke-dasharray="8 6"'
        marker = "url(#done)" if done else "url(#pend)"
        start = ' marker-start="%s"' % marker if both else ""
        path = "M " + " L ".join("%s %s" % point for point in points)
        self.add('<path d="%s" fill="none" stroke="%s" stroke-width="2" marker-end="%s"%s%s/>'
                 % (path, color, marker, start, dash))
        if label:
            # El contorno del color del fondo separa el rótulo de las líneas que cruza.
            self.add('<text x="%s" y="%s" font-size="12.5" fill="%s" text-anchor="%s" stroke="%s" '
                     'stroke-width="5" paint-order="stroke">%s</text>'
                     % (at[0], at[1], self.t["text"], anchor, self.t["bg"], escape(label)))

    def render(self):
        markers = "".join(
            '<marker id="%s" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            'orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="%s"/></marker>' % (name, self.t[name])
            for name in ("done", "pend"))
        return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" role="img" '
                'aria-label="Integración de sistemas de VitaCore" '
                'font-family="Segoe UI, Helvetica, Arial, sans-serif">\n<defs>%s</defs>\n'
                '<rect width="%d" height="%d" fill="%s"/>\n%s\n</svg>\n'
                % (WIDTH, HEIGHT, markers, WIDTH, HEIGHT, self.t["bg"], "\n".join(self.parts)))


def diagram(theme):
    c = Canvas(theme)
    t = c.t
    c.text(40, 46, "VitaCore · integración de sistemas", 26, weight=700)

    # Grupos
    c.rect(850, 228, 330, 516, t["group"], t["border"])
    c.text(866, 252, "Servicios · puertos internos", 13, t["muted"], 700)
    c.rect(420, 826, 1140, 122, t["group"], t["border"])
    c.text(620, 848, "Observabilidad · perfil de Compose «observability»", 13, t["muted"], 700)

    # Flechas antes que las tarjetas
    c.edge([(270, 462), (450, 462)], "HTTP :8080 · JWT", (360, 450))
    c.edge([(150, 390), (150, 150), (420, 150)], "OIDC + PKCE :8180", (285, 140))
    c.edge([(570, 410), (570, 205)], "JWKS", (580, 310), anchor="start")
    c.edge([(690, 462), (850, 462)], "/api/v1 y /fhir/r5", (770, 450), done=False)
    c.edge([(850, 265), (780, 265), (780, 165), (720, 165)], "JWKS", (790, 215), anchor="start")
    c.edge([(1015, 228), (1015, 195)], "claves", (1025, 217), done=False, anchor="start")
    c.edge([(570, 105), (570, 78), (1445, 78), (1445, 260)], "JDBC · base keycloak", (1180, 70))
    c.edge([(1180, 320), (1320, 320)], "JDBC · Flyway", (1250, 308))
    c.edge([(1180, 515), (1320, 515)], "eventos Avro", (1250, 503), done=False, both=True)
    c.edge([(1180, 675), (1320, 675)], "esquemas", (1250, 663), done=False)
    c.edge([(1445, 630), (1445, 574)], "usa Kafka", (1457, 607), anchor="start")
    c.edge([(930, 744), (930, 786), (540, 786), (540, 860)], "OTLP :4318", (735, 778), done=False)
    c.edge([(490, 522), (490, 860)], "OTLP", (480, 660), done=False, anchor="end")
    c.edge([(1100, 860), (1100, 744)], "scrape /actuator/prometheus", (1112, 806), done=False, anchor="start")
    c.edge([(660, 896), (730, 896)], "gRPC", (695, 886))
    c.edge([(1320, 896), (1210, 896)])
    c.edge([(1430, 930), (1430, 940), (830, 940), (830, 930)])

    # Entrada
    c.card(40, 390, 230, 150, None, "Clientes", ["Web de demo, clientes FHIR", "y colección de pruebas"],
           done=True)
    c.text(56, 520, "Paciente · personal · auditor", 12.5, t["muted"])
    c.card(420, 105, 300, 100, "keycloak", "Keycloak 26.8", ["OAuth2 / OIDC y MFA", "realm vitacore"])
    c.card(450, 410, 240, 112, "spring", "gateway", ["Spring Cloud Gateway", "valida el JWT"])
    c.text(522, 510, "rutas pendientes", 12.5, t["pend"], 700)

    # Servicios
    services = [
        ("identity", "usuarios, roles, pacientes"),
        ("scheduling", "disponibilidad y horas"),
        ("clinicalrecord", "ficha clínica"),
        ("audit", "auditoría consolidada"),
    ]
    for index, (name, role) in enumerate(services):
        y = 266 + index * 118
        c.card(866, y, 298, 104, "springboot", name, [role])
        c.text(938, y + 90, "esqueleto" if name != "identity" else "solo /api/v1/me", 12.5, t["pend"], 700)

    c.card(850, 105, 330, 88, None, "KMS (proveedor por definir)", ["Claves maestras por servicio"], done=False)

    # Datos y mensajería
    c.card(1320, 260, 250, 120, "postgresql", "PostgreSQL 18", ["una base por servicio", "y la de Keycloak"])
    c.card(1320, 460, 250, 112, "apachekafka", "Kafka 4.4", ["KRaft, 3 topics", "y sus .dlt"])
    c.card(1320, 632, 250, 100, "apacheavro", "Schema Registry", ["Confluent 8.4, Avro"])

    # Observabilidad
    c.card(420, 862, 240, 68, "opentelemetry", "OTel Collector", [])
    c.card(730, 862, 200, 68, "grafana", "Tempo", [])
    c.card(990, 862, 220, 68, "prometheus", "Prometheus", [])
    c.card(1320, 862, 220, 68, "grafana", "Grafana", [])

    # Herramientas
    tools = [("openjdk", "Java 21"), ("springboot", "Spring Boot 4.2"), ("springsecurity", "Spring Security"),
             ("gradle", "Gradle"), ("flyway", "Flyway"), ("docker", "Docker Compose"),
             ("githubactions", "GitHub Actions")]
    x = 46
    for slug, name in tools:
        c.logo(slug, x, 982, 30)
        c.text(x + 44, 1002, name, 14)
        x += 62 + len(name) * 8

    # Leyenda
    c.add('<path d="M 1270 990 L 1330 990" stroke="%s" stroke-width="3"/>' % t["done"])
    c.text(1342, 995, "Configurado y en uso", 13)
    c.add('<path d="M 1270 1018 L 1330 1018" stroke="%s" stroke-width="3" stroke-dasharray="8 6"/>' % t["pend"])
    c.text(1342, 1023, "Pendiente", 13)
    c.text(46, 1044, "Entorno local: todo por HTTP y solo en 127.0.0.1, con datos ficticios.", 12.5, t["muted"])
    return c.render()


for theme in THEMES:
    with io.open(os.path.join(HERE, "integracion-%s.svg" % theme), "w", encoding="utf-8", newline="\n") as out:
        out.write(diagram(theme))
