// The parts of three.js the 3D wiring view uses, bundled as one classic script (window.THREE3D) so it loads lazily
// with a plain <script> tag, from https or from a file. three.js is MIT licensed: https://github.com/mrdoob/three.js
export {
  WebGLRenderer, Scene, PerspectiveCamera, Group, Mesh, InstancedMesh, LineSegments, Line, Sprite,
  BoxGeometry, CylinderGeometry, SphereGeometry, TubeGeometry, PlaneGeometry, BufferGeometry, EdgesGeometry, ExtrudeGeometry, Shape,
  MeshStandardMaterial, MeshBasicMaterial, LineBasicMaterial, SpriteMaterial,
  CatmullRomCurve3, Vector3, Vector2, Box3, Sphere, Color, Matrix4, Quaternion, Euler, Object3D,
  HemisphereLight, DirectionalLight, AmbientLight, Raycaster, CanvasTexture, BufferAttribute, Float32BufferAttribute,
  DoubleSide, FrontSide, BackSide, AdditiveBlending, NormalBlending, SRGBColorSpace, RepeatWrapping, LinearFilter, MathUtils, REVISION
} from 'three';
export { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
