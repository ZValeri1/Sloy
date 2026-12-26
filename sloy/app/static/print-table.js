const viewport = document.querySelector('#table-viewport');
const placeholder = document.querySelector('#table-placeholder');
const controls = document.querySelector('#table-controls');
const slider = document.querySelector('#table-layer');
const count = document.querySelector('#table-layer-value');
const materialPicker = document.querySelector('.material-picker');
const materialValue = document.querySelector('#table-material-value');
const LAYER_MM = 0.2;

async function showPrintTable() {
  const [THREE, { OrbitControls }, { STLLoader }] = await Promise.all([
    import('three'),
    import('three/addons/controls/OrbitControls.js'),
    import('three/addons/loaders/STLLoader.js')
  ]);
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  const loader = new STLLoader();
  let base;
  let lettering;
  try {
    [base, lettering] = await Promise.all([
      loader.loadAsync('/static/print-table/base.stl'),
      loader.loadAsync('/static/print-table/text.stl')
    ]);
  } catch (error) {
    renderer.dispose();
    throw error;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.localClippingEnabled = true;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const canvas = renderer.domElement;
  canvas.tabIndex = 0;
  canvas.setAttribute('aria-label', viewport.dataset.modelLabel);
  canvas.setAttribute('aria-describedby', 'table-view-help');
  viewport.append(canvas);

  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight('#fff4e3', '#5b654e', 1.6));
  const lamp = new THREE.DirectionalLight('#fff0d9', 2);
  lamp.position.set(-25, -25, 50);
  lamp.castShadow = true;
  lamp.shadow.mapSize.set(512, 512);
  lamp.shadow.camera.left = -48;
  lamp.shadow.camera.right = 48;
  lamp.shadow.camera.top = 48;
  lamp.shadow.camera.bottom = -48;
  lamp.shadow.normalBias = 0.08;
  scene.add(lamp);

  const platform = new THREE.Mesh(new THREE.BoxGeometry(76, 52, 1.8),
    new THREE.MeshStandardMaterial({ color: '#4b5445', roughness: 0.88 }));
  platform.position.z = -0.92;
  platform.receiveShadow = true;
  scene.add(platform);
  const bedLines = [];
  for (let x = -35; x <= 35; x += 5) bedLines.push(x, -25, 0, x, 25, 0);
  for (let y = -25; y <= 25; y += 5) bedLines.push(-35, y, 0, 35, y, 0);
  const grid = new THREE.BufferGeometry();
  grid.setAttribute('position', new THREE.Float32BufferAttribute(bedLines, 3));
  scene.add(new THREE.LineSegments(grid,
    new THREE.LineBasicMaterial({ color: '#c4c6a9', transparent: true, opacity: 0.42 })));

  const plane = new THREE.Plane(new THREE.Vector3(0, 0, -1), 0);
  const bodies = [
    makeBody(THREE, base, plane, '#e9a687'),
    makeBody(THREE, lettering, plane, '#fff0d9')
  ];
  for (const body of bodies) scene.add(body.part, body.cap);

  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 300);
  camera.up.set(0, 0, 1);
  const orbit = new OrbitControls(camera, canvas);
  orbit.enablePan = false;
  orbit.enableZoom = false;
  orbit.minPolarAngle = 0.12;
  orbit.maxPolarAngle = 1.4;
  canvas.style.touchAction = 'pan-y';
  const render = () => renderer.render(scene, camera);
  const resize = () => {
    const { clientWidth: width, clientHeight: height } = viewport;
    if (!width || !height) return;
    const aspect = width / height;
    const halfHeight = Math.max(27, 40 / aspect);
    camera.left = -halfHeight * aspect;
    camera.right = halfHeight * aspect;
    camera.top = halfHeight;
    camera.bottom = -halfHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height, false);
    render();
  };
  const reset = () => {
    camera.position.set(26, -55, 74);
    orbit.update();
  };
  reset();
  orbit.addEventListener('change', render);
  document.querySelector('#table-reset').addEventListener('click', reset);
  const resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(viewport);

  canvas.addEventListener('keydown', event => {
    const turns = { ArrowLeft: [-0.15, 0], ArrowRight: [0.15, 0], ArrowUp: [0, 0.13], ArrowDown: [0, -0.13] };
    const turn = turns[event.key];
    if (!turn) return;
    event.preventDefault();
    const { x, y, z } = camera.position;
    const distance = Math.hypot(x, y, z);
    const azimuth = Math.atan2(y, x) + turn[0];
    const altitude = THREE.MathUtils.clamp(Math.atan2(z, Math.hypot(x, y)) + turn[1],
      Math.PI / 2 - orbit.maxPolarAngle, Math.PI / 2 - orbit.minPolarAngle);
    camera.position.set(distance * Math.cos(altitude) * Math.cos(azimuth),
      distance * Math.cos(altitude) * Math.sin(azimuth), distance * Math.sin(altitude));
    orbit.update();
  });

  const layers = Math.ceil(Number((Math.max(...bodies.map(body => body.top)) / LAYER_MM).toFixed(4)));
  slider.max = String(layers);
  slider.value = String(layers);
  const showLayers = () => {
    const layer = Number(slider.value);
    const height = layer * LAYER_MM;
    plane.constant = height + 0.0001;
    for (const body of bodies) {
      body.part.visible = height > body.bottom + 0.0001;
      body.cap.visible = body.part.visible && height < body.top - 0.0001;
      body.cap.position.z = height;
    }
    count.value = `${layer} / ${layers}`;
    slider.setAttribute('aria-valuetext', slider.dataset.layerLabel
      .replace('{layer}', layer).replace('{total}', layers));
    render();
  };
  const paint = () => {
    const selected = materialPicker.querySelector('input[name=material]:checked');
    const color = getComputedStyle(selected.nextElementSibling).getPropertyValue('--sample').trim();
    materialValue.value = selected.value;
    viewport.closest('.print-table').style.setProperty('--table-filament', color);
    bodies[0].part.material.color.set(color);
    render();
  };
  slider.addEventListener('input', showLayers);
  materialPicker.addEventListener('change', paint);
  materialValue.addEventListener('change', () => {
    const selected = materialPicker.querySelector(`input[value="${materialValue.value}"]`);
    selected.checked = true;
    selected.dispatchEvent(new Event('change', { bubbles: true }));
  });
  materialValue.disabled = false;
  window.addEventListener('pageshow', paint);
  paint();
  showLayers();
  resize();
  placeholder.hidden = true;
  controls.hidden = false;
}

function makeBody(THREE, geometry, plane, color) {
  geometry.computeBoundingBox();
  const { max, min } = geometry.boundingBox;
  const material = new THREE.MeshStandardMaterial({
    color, roughness: 0.52, clippingPlanes: [plane], clipShadows: true
  });
  const part = new THREE.Mesh(geometry, material);
  part.castShadow = true;
  part.receiveShadow = true;

  // The keychain parts are straight extrusions. Their top faces also describe an intermediate layer.
  const vertices = geometry.getAttribute('position');
  const faces = [];
  for (let i = 0; i < vertices.count; i += 3) {
    if (vertices.getZ(i) !== max.z || vertices.getZ(i + 1) !== max.z || vertices.getZ(i + 2) !== max.z) continue;
    for (let j = i; j < i + 3; j++) faces.push(vertices.getX(j), vertices.getY(j), 0);
  }
  const capGeometry = new THREE.BufferGeometry();
  capGeometry.setAttribute('position', new THREE.Float32BufferAttribute(faces, 3));
  capGeometry.computeVertexNormals();
  const capMaterial = material.clone();
  capMaterial.clippingPlanes = [];
  capMaterial.color = material.color;
  const cap = new THREE.Mesh(capGeometry, capMaterial);
  cap.receiveShadow = true;
  return { part, cap, top: max.z, bottom: min.z };
}

showPrintTable().catch(error => {
  placeholder.textContent = controls.dataset.unavailable;
  console.error(error);
});
