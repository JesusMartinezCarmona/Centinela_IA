import cv2
import face_recognition
import numpy as np
import sqlite3
import serial
import time
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from PyQt6.QtWidgets import (QApplication, QMainWindow, QPushButton, QLabel, 
                             QVBoxLayout, QHBoxLayout, QWidget, QListWidget, QFileDialog)
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtCore import QTimer

# --- CONFIGURACIÓN DE CORREO ---
EMAIL_EMISOR = "tu_correo@gmail.com"
EMAIL_RECEPTOR = "tu_correo@gmail.com"
PASSWORD_APP = "tu_password_de_aplicacion" # Generado en Google Security

class CentinelaPro(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SISTEMA CENTINELA IA - DASHBOARD")
        self.setGeometry(100, 100, 1100, 700)
        
        # Conexión Serial
        try:
            self.arduino = serial.Serial('COM5', 9600, timeout=1)
            time.sleep(2)
        except:
            self.arduino = None
            print("Corriendo sin Arduino (Modo Simulación)")

        # Base de Datos
        self.init_db()
        
        # Cargar Rostros Autorizados
        self.rostros_conocidos = []
        self.nombres_conocidos = []
        self.cargar_autorizados()

        # UI Layout
        self.init_ui()
        
        # Camara
        self.cap = cv2.VideoCapture(0)
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_frame)
        self.timer.start(30)
        
        self.last_intruder_time = 0

    def init_db(self):
        conn = sqlite3.connect('seguridad.db')
        conn.execute('''CREATE TABLE IF NOT EXISTS eventos 
                        (id INTEGER PRIMARY KEY, nombre TEXT, fecha TEXT, hora TEXT, foto TEXT)''')
        conn.close()

    def init_ui(self):
        main_layout = QHBoxLayout()
        
        # Lado Izquierdo: Video
        left_layout = QVBoxLayout()
        self.video_label = QLabel("Iniciando Cámara...")
        left_layout.addWidget(self.video_label)
        
        # Lado Derecho: Controles y Biblioteca
        right_layout = QVBoxLayout()
        self.status_label = QLabel("SISTEMA ACTIVO")
        self.status_label.setStyleSheet("font-size: 18px; color: green; font-weight: bold;")
        
        self.btn_biblioteca = QPushButton("VER BIBLIOTECA DE EVENTOS")
        self.btn_biblioteca.clicked.connect(self.ver_eventos)
        
        self.lista_eventos = QListWidget()
        
        right_layout.addWidget(self.status_label)
        right_layout.addWidget(self.btn_biblioteca)
        right_layout.addWidget(QLabel("Últimas Alertas:"))
        right_layout.addWidget(self.lista_eventos)
        
        widget = QWidget()
        main_layout.addLayout(left_layout, stretch=2)
        main_layout.addLayout(right_layout, stretch=1)
        widget.setLayout(main_layout)
        self.setCentralWidget(widget)

    def cargar_autorizados(self):
        if not os.path.exists('autorizados'): os.makedirs('autorizados')
        for file in os.listdir('autorizados'):
            img = face_recognition.load_image_file(f"autorizados/{file}")
            encoding = face_recognition.face_encodings(img)[0]
            self.rostros_conocidos.append(encoding)
            self.nombres_conocidos.append(file.split('.')[0])

    def enviar_alerta_correo(self, image_path):
        msg = MIMEMultipart()
        msg['Subject'] = '⚠️ ALERTA DE SEGURIDAD: DESCONOCIDO DETECTADO'
        msg.attach(MIMEText(f"Se ha detectado una persona no registrada en el riel de vigilancia.\nFecha: {datetime.now()}"))
        
        with open(image_path, 'rb') as f:
            img_data = f.read()
        msg.attach(MIMEImage(img_data, name="intruso.jpg"))
        
        try:
            server = smtplib.SMTP('smtp.gmail.com', 587)
            server.starttls()
            server.login(EMAIL_EMISOR, PASSWORD_APP)
            server.sendmail(EMAIL_EMISOR, EMAIL_RECEPTOR, msg.as_string())
            server.quit()
        except Exception as e:
            print(f"Error enviando correo: {e}")

    def update_frame(self):
        ret, frame = self.cap.read()
        if not ret: return
        
        # Reducir imagen para velocidad
        small_frame = cv2.resize(frame, (0, 0), fx=0.25, fy=0.25)
        rgb_small_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
        
        # Reconocimiento
        face_locations = face_recognition.face_locations(rgb_small_frame)
        face_encodings = face_recognition.face_encodings(rgb_small_frame, face_locations)
        
        for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
            matches = face_recognition.compare_faces(self.rostros_conocidos, face_encoding)
            name = "DESCONOCIDO"
            color = (0, 0, 255) # Rojo
            
            if True in matches:
                first_match_index = matches.index(True)
                name = self.nombres_conocidos[first_match_index]
                color = (0, 255, 0) # Verde
                
                # Si es alguien autorizado, apagar el seguimiento
                if self.arduino:
                    self.arduino.write(b'S') 

            else:
                # --- Lógica de Alerta para Desconocidos ---
                if time.time() - self.last_intruder_time > 30:
                    self.registrar_evento(frame)
                    self.last_intruder_time = time.time()
                

                centro_x_real = (left + (right - left) // 2) * 4
                self.control_riel(centro_x_real, frame.shape[1])

            # Dibujar en pantalla (escalando de nuevo)
            top *= 4; right *= 4; bottom *= 4; left *= 4
            cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
            cv2.putText(frame, name, (left, top-10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

        # Mostrar en GUI
        rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_image.shape
        q_img = QImage(rgb_image.data, w, h, ch * w, QImage.Format.Format_RGB888)
        self.video_label.setPixmap(QPixmap.fromImage(q_img))

    def control_riel(self, x, total_w):
        if not self.arduino: return
        tercio = total_w // 3
        if x < tercio: self.arduino.write(b'L')
        elif x > 2*tercio: self.arduino.write(b'R')
        else: self.arduino.write(b'C')

    def registrar_evento(self, frame):
        if not os.path.exists('biblioteca_eventos'): os.makedirs('biblioteca_eventos')
        filename = f"biblioteca_eventos/intruder_{int(time.time())}.jpg"
        cv2.imwrite(filename, frame)
        
        now = datetime.now()
        fecha = now.strftime("%Y-%m-%d")
        hora = now.strftime("%H:%M:%S")
        
        conn = sqlite3.connect('seguridad.db')
        conn.execute("INSERT INTO eventos (nombre, fecha, hora, foto) VALUES (?,?,?,?)", 
                     ("DESCONOCIDO", fecha, hora, filename))
        conn.commit()
        conn.close()
        
        self.lista_eventos.addItem(f"[{hora}] ALERTA: Desconocido")
        self.enviar_alerta_correo(filename)

    def ver_eventos(self):
        # Abrimos directamente la carpeta de imágenes para evitar conflictos con Windows
        try:
            if not os.path.exists('biblioteca_eventos'): 
                os.makedirs('biblioteca_eventos')
            os.startfile('biblioteca_eventos')
            print("Directorio de eventos abierto correctamente.")
        except Exception as e:
            print(f"Error al abrir la carpeta: {e}")

if __name__ == "__main__":
    app = QApplication([])
    window = CentinelaPro()
    window.show()
    app.exec()