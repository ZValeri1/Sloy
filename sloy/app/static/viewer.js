// Просмотр моделей (three.js). Модели в мм, ось Z — вверх, как в слайсере.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { STLLoader } from 'three/addons/loaders/STLLoader.js';

export function createViewer(el) {
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  el.prepend(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#eddfcb');
  const camera = new THREE.PerspectiveCamera(35, 1, 0.5, 5000);
  camera.up.set(0, 0, 1);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;

  scene.add(new THREE.HemisphereLight(0xfff8ec, 0x908168, 1.6));
  const key = new THREE.DirectionalLight(0xffffff, 1.6);
  key.position.set(-80, -120, 200);
  scene.add(key);
  const rim = new THREE.DirectionalLight(0xffffff, 0.5);
  rim.position.set(120, 140, 60);
  scene.add(rim);

  // стол принтера с сеткой 10 мм
  const bed = new THREE.Group();
  const plate = new THREE.Mesh(new THREE.PlaneGeometry(220, 220),
    new THREE.MeshStandardMaterial({ color: '#decfb9', roughness: 0.9 }));
  plate.position.z = -0.05;
  bed.add(plate);
  const grid = new THREE.GridHelper(220, 22, 0xac947d, 0xc3b09a);
  grid.rotation.x = Math.PI / 2;
  bed.add(grid);
  scene.add(bed);

  const group = new THREE.Group();
  scene.add(group);
  const loader = new STLLoader();
  let lastSize = null;
  let token = 0;

  function resize() {
    const w = el.clientWidth, h = el.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    renderer.domElement.style.width = '100%';
    renderer.domElement.style.height = '100%';
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(el);
  resize();

  function fit(box, force) {
    const size = box.getSize(new THREE.Vector3());
    const maxDim = Math.max(size.x, size.y, size.z, 10);
    const changed = !lastSize || Math.abs(maxDim - lastSize) / lastSize > 0.25;
    if (!force && !changed) return;
    lastSize = maxDim;
    const center = box.getCenter(new THREE.Vector3());
    const dist = maxDim / (2 * Math.tan((camera.fov * Math.PI) / 360)) * 1.35;
    camera.position.set(center.x - dist * 0.35, center.y - dist * 0.8, center.z + dist * 0.65);
    controls.target.copy(center);
    controls.update();
  }

  // models: [{url, color}]
  async function show(models, { force = false, scale = 1 } = {}) {
    const my = ++token;
    const geoms = await Promise.all(models.map(m => loader.loadAsync(m.url)));
    if (my !== token) return;                       // пришёл более новый запрос
    group.clear();
    group.scale.setScalar(scale);
    geoms.forEach((g, i) => {
      g.computeVertexNormals();
      const mesh = new THREE.Mesh(g, new THREE.MeshStandardMaterial({
        color: models[i].color || '#F4F5F7', roughness: 0.55, metalness: 0.0, flatShading: true,
      }));
      group.add(mesh);
    });
    fit(new THREE.Box3().setFromObject(group), force);
  }

  function setColor(i, color) {
    const m = group.children[i];
    if (m) m.material.color.set(color);
  }

  (function loop() {
    if (el.clientWidth && el.clientHeight) {
      controls.update();
      renderer.render(scene, camera);
    }
    requestAnimationFrame(loop);
  })();

  return { show, setColor, setScale: (x, y = x, z = x) => group.scale.set(x, y, z) };
}

