"""Interactive Three.js 3D hero visual (floating server network nodes) with Canvas fallback."""

import json
from typing import Dict, List, Optional

import streamlit.components.v1 as components


def render_3d_network_hero(
    title: str = "DEVOPS MONITOR PRO",
    subtitle: str = "Live Infrastructure Mesh & Telemetry",
    servers: Optional[List[Dict]] = None,
    height: int = 180,
    lazy_load: bool = True,
) -> None:
    """Render a lightweight, mouse-reactive Three.js 3D server constellation banner.

    - Uses low-poly spheres and line segments (~20 nodes) capped at DPR 1.75 for
      fast load and 60fps performance on desktop and mobile.
    - Falls back cleanly to an animated HTML5 Canvas 2D mesh if WebGL or the
      Three.js CDN script is unavailable.
    - Lazy loads Three.js to improve initial page load performance.
    """
    node_payload = []
    for srv in (servers or [])[:16]:
        node_payload.append(
            {
                "name": str(srv.get("name", "node"))[:24],
                "health": str(srv.get("health_status", "unknown")).lower(),
            }
        )

    nodes_json = json.dumps(node_payload)
    safe_title = json.dumps(title)
    safe_subtitle = json.dumps(subtitle)

    html_doc = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <style>
      html, body {{
        margin: 0;
        padding: 0;
        width: 100%;
        height: 100%;
        overflow: hidden;
        background: transparent;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      }}
      .hero-wrap {{
        position: relative;
        width: 100%;
        height: {height}px;
        border-radius: 16px;
        overflow: hidden;
        background:
          radial-gradient(circle at 20% 20%, rgba(56, 189, 248, 0.16), transparent 50%),
          radial-gradient(circle at 82% 75%, rgba(16, 185, 129, 0.10), transparent 45%),
          linear-gradient(135deg, rgba(10, 16, 31, 0.96) 0%, rgba(15, 23, 42, 0.92) 100%);
        border: 1px solid rgba(56, 189, 248, 0.22);
        box-sizing: border-box;
      }}
      canvas {{
        display: block;
        width: 100%;
        height: 100%;
      }}
      .hud-overlay {{
        position: absolute;
        inset: 0;
        pointer-events: none;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        padding: 18px 22px;
        box-sizing: border-box;
      }}
      .hud-top {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
      }}
      .badge {{
        display: inline-flex;
        align-items: center;
        gap: 8px;
        font-size: 11px;
        font-weight: 600;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: #E2E8F0;
        background: rgba(7, 11, 20, 0.68);
        border: 1px solid rgba(56, 189, 248, 0.30);
        border-radius: 999px;
        padding: 5px 12px;
        backdrop-filter: blur(8px);
      }}
      .dot {{
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: #38BDF8;
        box-shadow: 0 0 8px #38BDF8;
      }}
      .hint {{
        font-size: 11px;
        color: #94A3B8;
        background: rgba(7, 11, 20, 0.55);
        padding: 4px 10px;
        border-radius: 999px;
        border: 1px solid rgba(148, 163, 184, 0.14);
      }}
      .hud-bottom h1 {{
        margin: 0;
        font-size: clamp(1.1rem, 2.5vw, 1.55rem);
        font-weight: 700;
        color: #F8FAFC;
        letter-spacing: -0.02em;
      }}
      .hud-bottom p {{
        margin: 4px 0 0 0;
        font-size: clamp(0.76rem, 1.4vw, 0.9rem);
        color: #94A3B8;
      }}
      .loading-indicator {{
        position: absolute;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%);
        color: #94A3B8;
        font-size: 12px;
        pointer-events: none;
      }}
      @media (max-width: 600px) {{
        .hint {{ display: none; }}
        .hud-overlay {{ padding: 14px 16px; }}
      }}
    </style>
    </head>
    <body>
      <div class="hero-wrap" id="heroWrap">
        <canvas id="sceneCanvas"></canvas>
        <div class="loading-indicator" id="loadingIndicator">Loading 3D mesh...</div>
        <div class="hud-overlay">
          <div class="hud-top">
            <span class="badge"><span class="dot"></span>3D TELEMETRY MESH</span>
            <span class="hint">Move pointer to orbit</span>
          </div>
          <div class="hud-bottom">
            <h1 id="heroTitle"></h1>
            <p id="heroSub"></p>
          </div>
        </div>
      </div>

      <script>
        (function () {{
          document.getElementById("heroTitle").textContent = {safe_title};
          document.getElementById("heroSub").textContent = {safe_subtitle};

          const serverNodes = {nodes_json};
          const wrap = document.getElementById("heroWrap");
          const canvas = document.getElementById("sceneCanvas");
          const loadingIndicator = document.getElementById("loadingIndicator");
          const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

          const HEALTH_HEX = {{
            healthy: 0x10b981,
            warning: 0xf59e0b,
            critical: 0xef4444,
            offline: 0x64748b,
            unknown: 0x38bdf8
          }};

          let targetX = 0, targetY = 0;
          function onPointer(clientX, clientY) {{
            const rect = wrap.getBoundingClientRect();
            if (!rect.width || !rect.height) return;
            targetX = ((clientX - rect.left) / rect.width - 0.5) * 2;
            targetY = ((clientY - rect.top) / rect.height - 0.5) * 2;
          }}
          wrap.addEventListener("mousemove", (e) => onPointer(e.clientX, e.clientY));
          wrap.addEventListener("touchmove", (e) => {{
            if (e.touches && e.touches[0]) onPointer(e.touches[0].clientX, e.touches[0].clientY);
          }}, {{ passive: true }});

          function hideLoading() {{
            if (loadingIndicator) loadingIndicator.style.display = "none";
          }}

          function startCanvasFallback() {{
            hideLoading();
            const ctx = canvas.getContext("2d");
            if (!ctx) return;
            const pts = [];
            const count = Math.max(14, serverNodes.length || 14);
            for (let i = 0; i < count; i++) {{
              const srv = serverNodes[i];
              const color = srv && srv.health === "critical" ? "#EF4444"
                          : srv && srv.health === "warning" ? "#F59E0B"
                          : srv && srv.health === "healthy" ? "#10B981" : "#38BDF8";
              pts.push({{
                x: Math.random(), y: Math.random(),
                vx: (Math.random() - 0.5) * 0.0018,
                vy: (Math.random() - 0.5) * 0.0018,
                r: i === 0 ? 5 : 3.2,
                color
              }});
            }}
            function draw() {{
              const w = canvas.width = wrap.clientWidth;
              const h = canvas.height = wrap.clientHeight;
              ctx.clearRect(0, 0, w, h);
              for (let i = 0; i < pts.length; i++) {{
                const p = pts[i];
                if (!reducedMotion) {{
                  p.x = (p.x + p.vx + 1) % 1;
                  p.y = (p.y + p.vy + 1) % 1;
                }}
                const px = p.x * w + targetX * 12;
                const py = p.y * h + targetY * 8;
                for (let j = i + 1; j < pts.length; j++) {{
                  const q = pts[j];
                  const qx = q.x * w + targetX * 12;
                  const qy = q.y * h + targetY * 8;
                  const dist = Math.hypot(px - qx, py - qy);
                  if (dist < 130) {{
                    ctx.strokeStyle = `rgba(56, 189, 248, ${{0.26 * (1 - dist / 130)}})`;
                    ctx.lineWidth = 1;
                    ctx.beginPath();
                    ctx.moveTo(px, py);
                    ctx.lineTo(qx, qy);
                    ctx.stroke();
                  }}
                }}
                ctx.fillStyle = p.color;
                ctx.beginPath();
                ctx.arc(px, py, p.r, 0, Math.PI * 2);
                ctx.fill();
              }}
              if (!reducedMotion) requestAnimationFrame(draw);
            }}
            draw();
          }}

          function loadThreeJS() {{
            return new Promise((resolve, reject) => {{
              const script = document.createElement("script");
              script.src = "https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js";
              script.crossOrigin = "anonymous";
              script.referrerPolicy = "no-referrer";
              script.onload = resolve;
              script.onerror = reject;
              document.head.appendChild(script);
            }});
          }}

          async function initThreeJS() {{
            try {{
              await loadThreeJS();
            }} catch (err) {{
              startCanvasFallback();
              return;
            }}

            let renderer;
            try {{
              renderer = new THREE.WebGLRenderer({{ canvas, alpha: true, antialias: true }});
            }} catch (err) {{
              startCanvasFallback();
              return;
            }}

            hideLoading();
            renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
            renderer.setSize(wrap.clientWidth, wrap.clientHeight);

            const scene = new THREE.Scene();
            const camera = new THREE.PerspectiveCamera(
              48, wrap.clientWidth / Math.max(1, wrap.clientHeight), 0.1, 100
            );
            camera.position.set(0, 0.6, 8.6);

            const group = new THREE.Group();
            group.position.x = 1.8;
            scene.add(group);

            // Wireframe core network globe
            const globeGeo = new THREE.IcosahedronGeometry(2.1, 1);
            const globeWire = new THREE.WireframeGeometry(globeGeo);
            const globeLines = new THREE.LineSegments(
              globeWire,
              new THREE.LineBasicMaterial({{ color: 0x38bdf8, transparent: true, opacity: 0.24 }})
            );
            group.add(globeLines);

            // Orbiting server nodes
            const nodeCount = Math.max(12, serverNodes.length);
            const nodeMeshes = [];
            const linkPositions = [];
            const sphereGeo = new THREE.SphereGeometry(0.11, 10, 10);

            for (let i = 0; i < nodeCount; i++) {{
              const phi = Math.acos(1 - (2 * (i + 0.5)) / nodeCount);
              const theta = Math.PI * (1 + Math.sqrt(5)) * i;
              const radius = 2.65 + (i % 3) * 0.28;
              const x = radius * Math.sin(phi) * Math.cos(theta);
              const y = radius * Math.cos(phi) * 0.72;
              const z = radius * Math.sin(phi) * Math.sin(theta);

              const health = serverNodes[i] ? serverNodes[i].health : "unknown";
              const colorHex = HEALTH_HEX[health] || 0x38bdf8;
              const mat = new THREE.MeshBasicMaterial({{ color: colorHex }});
              const mesh = new THREE.Mesh(sphereGeo, mat);
              mesh.position.set(x, y, z);
              mesh.userData = {{ basePos: new THREE.Vector3(x, y, z), phase: i * 0.6 }};
              group.add(mesh);
              nodeMeshes.push(mesh);

              linkPositions.push(0, 0, 0, x, y, z);
            }}

            const linkGeo = new THREE.BufferGeometry();
            linkGeo.setAttribute("position", new THREE.Float32BufferAttribute(linkPositions, 3));
            const linkLines = new THREE.LineSegments(
              linkGeo,
              new THREE.LineBasicMaterial({{ color: 0x38bdf8, transparent: true, opacity: 0.18 }})
            );
            group.add(linkLines);

            function onResize() {{
              const w = wrap.clientWidth;
              const h = Math.max(1, wrap.clientHeight);
              camera.aspect = w / h;
              camera.updateProjectionMatrix();
              renderer.setSize(w, h);
              group.position.x = w < 560 ? 0.4 : 1.8;
            }}
            window.addEventListener("resize", onResize);
            onResize();

            let clock = 0;
            function animate() {{
              clock += 0.015;
              if (!reducedMotion) {{
                group.rotation.y += (targetX * 0.55 + clock * 0.16 - group.rotation.y) * 0.04;
                group.rotation.x += (targetY * 0.32 - group.rotation.x) * 0.04;
                for (const m of nodeMeshes) {{
                  const b = m.userData.basePos;
                  const offset = Math.sin(clock * 1.8 + m.userData.phase) * 0.06;
                  m.position.set(b.x, b.y + offset, b.z);
                }}
              }}
              renderer.render(scene, camera);
              if (!reducedMotion) requestAnimationFrame(animate);
            }}
            animate();
          }}

          // Lazy load Three.js after page is interactive
          if ("requestIdleCallback" in window) {{
            requestIdleCallback(() => initThreeJS(), {{ timeout: 2000 }});
          }} else {{
            setTimeout(initThreeJS, 100);
          }}
        }})();
      </script>
    </body>
    </html>
    """
    components.html(html_doc, height=height + 6, scrolling=False)
