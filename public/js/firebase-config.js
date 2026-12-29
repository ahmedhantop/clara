import { initializeApp } from "https://www.gstatic.com/firebasejs/10.14.0/firebase-app.js";
import { getFirestore } from "https://www.gstatic.com/firebasejs/10.14.0/firebase-firestore.js";
import { getAuth } from "https://www.gstatic.com/firebasejs/10.14.0/firebase-auth.js";

const firebaseConfig = {
  apiKey: "AIzaSyCHrlGU-S3Sgb38jXukC1u4gDpEtwMgEho",
  authDomain: "clara-4d20a.firebaseapp.com",
  projectId: "clara-4d20a",
  storageBucket: "clara-4d20a.firebasestorage.app",
  messagingSenderId: "1090405460364",
  appId: "1:1090405460364:web:5a96cb67efad5c60844ea9",
  measurementId: "G-PWDSE1T5JF"
};

const app = initializeApp(firebaseConfig);
export const db = getFirestore(app);
export const auth = getAuth(app);