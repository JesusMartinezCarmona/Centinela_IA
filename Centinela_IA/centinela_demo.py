import cv2
import serial
import time

# 1. Configuración de Hardware
puerto_serial = 'COM5' 
try:
    arduino = serial.Serial(puerto_serial, 9600, timeout=1)
    time.sleep(2)
    print("¡Conexión exitosa con el riel físico (Arduino)!")
except:
    print("Error: No se encuentra el Arduino. Revisa el puerto COM.")
    exit()

# 2. Iniciar cámara local
cap = cv2.VideoCapture(0)

# Cargar el modelo ligero de OpenCV para la prueba rápida
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

print("Cámara activa. Muévete de izquierda a derecha. Presiona 'q' para salir.")

while True:
    ret, frame = cap.read()
    if not ret: break

    # Modo espejo para mayor comodidad al moverse
    frame = cv2.flip(frame, 1)
    height, width, _ = frame.shape
    tercio = width // 3

    # Detección
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    rostros = face_cascade.detectMultiScale(gray, 1.3, 5)

    if len(rostros) > 0:
        (x, y, w, h) = rostros[0]
        x_objetivo = x + (w // 2) # Calculamos el centro de tu cara

        cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)

        # 3. Lógica de Control de Zonas y Envío Serial
        if x_objetivo < tercio:
            arduino.write(b'L')
            cv2.putText(frame, "IZQUIERDA (Pin 2)", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        elif x_objetivo > (2 * tercio):
            arduino.write(b'R')
            cv2.putText(frame, "DERECHA (Pin 4)", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 0), 2)
        else:
            arduino.write(b'C')
            cv2.putText(frame, "CENTRO (Pin 3)", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
    else:
        arduino.write(b'S') # Standby si no hay nadie
        cv2.putText(frame, "STANDBY - Buscando objetivo...", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

    # Dibujar las divisiones del "Riel" en pantalla
    cv2.line(frame, (tercio, 0), (tercio, height), (255, 255, 255), 1)
    cv2.line(frame, (2*tercio, 0), (2*tercio, height), (255, 255, 255), 1)

    cv2.imshow('Centinela-IA - Demo HIL', frame)

    if cv2.waitKey(1) & 0xFF == ord('q'): break

# Apagar todo al salir
arduino.write(b'S')
arduino.close()
cap.release()
cv2.destroyAllWindows()