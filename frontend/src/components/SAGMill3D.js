import { useEffect, useRef } from 'react';
import * as THREE from 'three';

export default function SAGMill3D({ chargeLevel, state }) {
  const mountRef = useRef(null);
  const sceneRef = useRef(null);

  useEffect(() => {
    const mount = mountRef.current;
    const w = mount.clientWidth;
    const h = mount.clientHeight;

    // ── Renderer ─────────────────────────────────────────────────────
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(w, h);
    renderer.shadowMap.enabled = true;
    mount.appendChild(renderer.domElement);

    // ── Scene ────────────────────────────────────────────────────────
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0f172a);

    // ── Camera ───────────────────────────────────────────────────────
    const camera = new THREE.PerspectiveCamera(45, w / h, 0.1, 100);
    camera.position.set(6, 3, 7);
    camera.lookAt(0, 0, 0);

    // ── Luces ────────────────────────────────────────────────────────
    scene.add(new THREE.AmbientLight(0xffffff, 0.4));
    const dirLight = new THREE.DirectionalLight(0xffffff, 1.0);
    dirLight.position.set(5, 8, 5);
    dirLight.castShadow = true;
    scene.add(dirLight);
    const fillLight = new THREE.DirectionalLight(0x3b82f6, 0.3);
    fillLight.position.set(-5, 2, -5);
    scene.add(fillLight);

    // ── Color según estado ───────────────────────────────────────────
    const stateColors = { 1: 0x1a6b3a, 2: 0xb45309, 3: 0x9b1c1c, 4: 0x4a5568 };
    const shellColor  = stateColors[state] || 0x1a6b3a;

    // ── Cuerpo principal del molino (cilindro horizontal) ────────────
    const shellGeo  = new THREE.CylinderGeometry(1.4, 1.4, 4.5, 32);
    const shellMat  = new THREE.MeshStandardMaterial({
      color: shellColor, metalness: 0.7, roughness: 0.3
    });
    const shell = new THREE.Mesh(shellGeo, shellMat);
    shell.rotation.z = Math.PI / 2;
    shell.castShadow = true;
    scene.add(shell);

    // ── Tapas del molino ─────────────────────────────────────────────
    [2.25, -2.25].forEach(x => {
      const capGeo = new THREE.CylinderGeometry(1.4, 1.4, 0.15, 32);
      const cap    = new THREE.Mesh(capGeo, new THREE.MeshStandardMaterial({
        color: 0x334155, metalness: 0.8, roughness: 0.2
      }));
      cap.rotation.z = Math.PI / 2;
      cap.position.x = x;
      scene.add(cap);
    });

    // ── Trunnions (ejes de cojinete) ─────────────────────────────────
    [2.5, -2.5].forEach(x => {
      const tGeo = new THREE.CylinderGeometry(0.3, 0.3, 0.8, 16);
      const t    = new THREE.Mesh(tGeo, new THREE.MeshStandardMaterial({
        color: 0x64748b, metalness: 0.9, roughness: 0.1
      }));
      t.rotation.z = Math.PI / 2;
      t.position.x = x;
      scene.add(t);
    });

    // ── Soporte / base ───────────────────────────────────────────────
    [-2.8, 2.8].forEach(x => {
      const baseGeo = new THREE.BoxGeometry(0.4, 1.2, 2.0);
      const base    = new THREE.Mesh(baseGeo, new THREE.MeshStandardMaterial({
        color: 0x1e293b, metalness: 0.5, roughness: 0.5
      }));
      base.position.set(x, -1.8, 0);
      base.castShadow = true;
      scene.add(base);
    });

    // ── Carga interna (pulpa + bolas) visible como fill ──────────────
    const fillPct  = Math.min(Math.max(chargeLevel / 100, 0.1), 0.55);
    const fillH    = fillPct * 2.8 - 1.4;
    const fillGeo  = new THREE.CylinderGeometry(1.35, 1.35, 4.3, 32, 1, false,
      Math.PI, Math.PI);
    const fillMat  = new THREE.MeshStandardMaterial({
      color: 0xc8962e, metalness: 0.1, roughness: 0.8, transparent: true, opacity: 0.85
    });
    const fill = new THREE.Mesh(fillGeo, fillMat);
    fill.rotation.z = Math.PI / 2;
    fill.position.y = fillH - 0.7;
    scene.add(fill);

    // ── Motor eléctrico ──────────────────────────────────────────────
    const motorGeo = new THREE.CylinderGeometry(0.5, 0.5, 1.2, 16);
    const motor    = new THREE.Mesh(motorGeo, new THREE.MeshStandardMaterial({
      color: 0x1e40af, metalness: 0.6, roughness: 0.4
    }));
    motor.rotation.z = Math.PI / 2;
    motor.position.set(-3.8, 0, 0);
    scene.add(motor);

    // ── Piñón de transmisión ─────────────────────────────────────────
    const gearGeo = new THREE.TorusGeometry(0.4, 0.08, 8, 24);
    const gear    = new THREE.Mesh(gearGeo, new THREE.MeshStandardMaterial({
      color: 0x475569, metalness: 0.9, roughness: 0.1
    }));
    gear.position.set(-3.0, 0, 0);
    scene.add(gear);

    // ── Grid del suelo ───────────────────────────────────────────────
    const grid = new THREE.GridHelper(12, 12, 0x1e293b, 0x1e293b);
    grid.position.y = -2.5;
    scene.add(grid);

    // ── Animación ────────────────────────────────────────────────────
    let frameId;
    const animate = () => {
      frameId = requestAnimationFrame(animate);
      shell.rotation.x += 0.008;
      fill.rotation.x  += 0.008;
      gear.rotation.z  += 0.04;
      // Rotación suave de cámara
      const t = Date.now() * 0.0003;
      camera.position.x = Math.sin(t) * 8;
      camera.position.z = Math.cos(t) * 8;
      camera.lookAt(0, 0, 0);
      renderer.render(scene, camera);
    };
    animate();
    sceneRef.current = { renderer, frameId };

    return () => {
      cancelAnimationFrame(frameId);
      renderer.dispose();
      if (mount.contains(renderer.domElement)) {
        mount.removeChild(renderer.domElement);
      }
    };
  }, [chargeLevel, state]);

  return (
    <div ref={mountRef} style={{ width: '100%', height: '320px', borderRadius: 12, overflow: 'hidden' }} />
  );
}