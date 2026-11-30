import { initializeApp } from "firebase/app";
import { getAnalytics } from "firebase/analytics";
// TODO: Add SDKs for Firebase products that you want to use
// https://firebase.google.com/docs/web/setup#available-libraries

// Your web app's Firebase configuration
// For Firebase JS SDK v7.20.0 and later, measurementId is optional
const firebaseConfig = {
  apiKey: "AIzaSyCHrlGU-S3Sgb38jXukC1u4gDpEtwMgEho",
  authDomain: "clara-4d20a.firebaseapp.com",
  projectId: "clara-4d20a",
  storageBucket: "clara-4d20a.firebasestorage.app",
  messagingSenderId: "1090405460364",
  appId: "1:1090405460364:web:5a96cb67efad5c60844ea9",
  measurementId: "G-PWDSE1T5JF"
};

// Initialize Firebase
const app = initializeApp(firebaseConfig);
const analytics = getAnalytics(app);