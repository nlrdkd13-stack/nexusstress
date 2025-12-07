#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AUTO-UPDATER PYTHON - NEXUS STRESSER
Lance main_controller.py et vérifie les mises à jour automatiquement
Met à jour les méthodes depuis l'API check_updates.php
Récupère tous les fichiers depuis ./CODEMACHINE/ sur l'hébergeur
Système anti-crash avec redémarrage automatique
"""

import os
import sys
import time
import json
import requests
import subprocess
import shutil
import hashlib
import signal
import glob

# Configuration
API_URL = "https://nexus-stresser.fr/panel/api/check_updates.php"
UPDATE_CHECK_INTERVAL = 4  # Vérification toutes les 4 secondes
BACKUP_DIR = "./backups"  # Dossier de sauvegarde
UPDATE_TXT_DIR = "."  # Dossier contenant les fichiers .txt de mise à jour

class AutoUpdater:
    def __init__(self):
        self.main_controller_process = None  # Processus main_controller.py
        self.is_running = True
        self.applied_updates = set()  # Set des IDs de mises à jour déjà appliquées
        
        # Variables anti-crash
        self.restart_count = 0
        self.max_restarts = 100  # Limite de redémarrages pour éviter les boucles infinies
        self.restart_delay = 5   # Délai en secondes avant redémarrage
        
        # Créer les dossiers nécessaires
        os.makedirs(BACKUP_DIR, exist_ok=True)
        
        # Charger les mises à jour déjà appliquées depuis les fichiers .txt
        self.load_applied_updates()
        
        # Gestion des signaux pour arrêt propre
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
        
    def load_applied_updates(self):
        """Charge les IDs des mises à jour déjà appliquées depuis les fichiers .txt"""
        self.log("📋 Chargement des mises à jour déjà appliquées...")
        
        # Chercher tous les fichiers .txt de mise à jour
        txt_files = glob.glob(os.path.join(UPDATE_TXT_DIR, "update_*.txt"))
        
        for txt_file in txt_files:
            try:
                with open(txt_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    
                # Extraire l'ID de mise à jour
                for line in content.split('\n'):
                    if line.startswith('UPDATE_ID:'):
                        update_id = line.split(':', 1)[1].strip()
                        status_line = [l for l in content.split('\n') if l.startswith('STATUS:')]
                        if status_line:
                            status = status_line[0].split(':', 1)[1].strip()
                            if status == 'applied':
                                self.applied_updates.add(update_id)
                                self.log(f"✅ Mise à jour {update_id} déjà appliquée (détectée via {txt_file})")
                            else:
                                self.log(f"⏳ Mise à jour {update_id} en attente (détectée via {txt_file})")
                        break
                        
            except Exception as e:
                self.log(f"⚠️ Erreur lecture fichier {txt_file}: {e}")
                
        self.log(f"📊 {len(self.applied_updates)} mises à jour déjà appliquées chargées")
        
    def update_txt_file_status(self, update_id, status):
        """Met à jour le statut dans le fichier .txt correspondant"""
        try:
            # Chercher le fichier .txt contenant cette mise à jour
            txt_files = glob.glob(os.path.join(UPDATE_TXT_DIR, "update_*.txt"))
            
            for txt_file in txt_files:
                try:
                    with open(txt_file, 'r', encoding='utf-8') as f:
                        content = f.read()
                        
                    if f"UPDATE_ID: {update_id}" in content:
                        # Mettre à jour le statut
                        new_content = content.replace("STATUS: pending", f"STATUS: {status}")
                        if status == 'applied':
                            new_content += f"\nAPPLIED_AT: {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
                            
                        # Réécrire le fichier
                        with open(txt_file, 'w', encoding='utf-8') as f:
                            f.write(new_content)
                            
                        self.log(f"📝 Fichier {txt_file} mis à jour avec le statut: {status}")
                        return True
                        
                except Exception as e:
                    self.log(f"⚠️ Erreur mise à jour fichier {txt_file}: {e}")
                    
        except Exception as e:
            self.log(f"❌ Erreur mise à jour statut fichier .txt: {e}")
            
        return False
        
    def signal_handler(self, signum, frame):
        """Gère l'arrêt propre du programme"""
        print(f"\n⚠️ Signal {signum} reçu, arrêt en cours...")
        self.stop_main_controller()
        self.is_running = False
        sys.exit(0)
        
    def log(self, message):
        """Affiche un message avec timestamp"""
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{timestamp}] {message}")
        
    def check_for_updates(self):
        """Vérifie s'il y a des mises à jour disponibles"""
        try:
            response = requests.get(f"{API_URL}?action=check", timeout=10, verify=False)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('success'):
                    updates = data.get('updates', {})
                    if updates.get('has_update'):
                        update_id = updates.get('update_id')
                        
                        # Vérifier si cette mise à jour a déjà été appliquée
                        if update_id in self.applied_updates:
                            self.log(f"⏭️ Mise à jour {update_id} déjà appliquée, ignorée")
                            return None
                            
                        self.log(f"🔔 MISE À JOUR DÉTECTÉE: Version {updates['version']}")
                        self.log(f"📝 Description: {updates['description']}")
                        self.log(f"🆔 ID: {update_id}")
                        self.log(f"📁 Fichiers à mettre à jour: {len(updates.get('files', []))}")
                        
                        # Afficher le temps restant avant auto-application
                        time_remaining = updates.get('time_remaining_formatted', 'N/A')
                        self.log(f"⏰ Temps restant avant auto-application: {time_remaining}")
                        
                        # Afficher les détails des fichiers
                        for file_info in updates.get('files', []):
                            filename = file_info.get('filename', 'N/A')
                            size = file_info.get('size', 0)
                            has_content = 'content' in file_info and file_info['content'] is not None
                            self.log(f"   📄 {filename}: {size} bytes - Contenu: {'✅' if has_content else '❌'}")
                        
                        return updates
                    else:
                        # Vérifier s'il y a un message d'auto-application
                        message = updates.get('message', '')
                        if message:
                            self.log(f"ℹ️ {message}")
                        else:
                            self.log("✅ Aucune mise à jour disponible")
                else:
                    self.log(f"❌ Erreur API: {data.get('error', 'Unknown error')}")
            else:
                self.log(f"❌ Erreur HTTP: {response.status_code}")
                
        except Exception as e:
            self.log(f"❌ Erreur vérification mises à jour: {e}")
            
        return None
        
    def backup_current_files(self):
        """Sauvegarde les fichiers actuels"""
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        backup_path = os.path.join(BACKUP_DIR, f"backup_{timestamp}")
        os.makedirs(backup_path, exist_ok=True)
        
        # Sauvegarder main_controller.py
        if os.path.exists("main_controller.py"):
            try:
                shutil.copy2("main_controller.py", os.path.join(backup_path, "main_controller.py"))
                self.log(f"💾 Sauvegarde: main_controller.py -> {backup_path}")
            except Exception as e:
                self.log(f"❌ Erreur sauvegarde main_controller.py: {e}")
        
        # Sauvegarder le dossier methods
        if os.path.exists("methods"):
            try:
                methods_backup = os.path.join(backup_path, "methods")
                shutil.copytree("methods", methods_backup)
                self.log(f"💾 Sauvegarde: methods/ -> {methods_backup}")
            except Exception as e:
                self.log(f"❌ Erreur sauvegarde methods/: {e}")
                    
        return backup_path
        
    def stop_main_controller(self):
        """Arrête main_controller.py"""
        self.log("🛑 Arrêt de main_controller.py...")
        
        if self.main_controller_process and self.main_controller_process.poll() is None:
            try:
                self.main_controller_process.terminate()
                self.main_controller_process.wait(timeout=10)
                self.log("✅ main_controller.py arrêté")
            except:
                self.main_controller_process.kill()
                self.log("⚠️ main_controller.py forcé à s'arrêter")
        
        # Arrêter aussi tous les processus Python qui pourraient être des attaques
        try:
            import psutil
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    cmdline = proc.info['cmdline']
                    if cmdline and any('main_controller.py' in arg for arg in cmdline):
                        self.log(f"🛑 Arrêt de main_controller.py (PID: {proc.info['pid']})")
                        proc.terminate()
                        proc.wait(timeout=10)
                        self.log("✅ main_controller.py arrêté")
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.TimeoutExpired):
                    continue
        except ImportError:
            self.log("⚠️ psutil non disponible, arrêt manuel")
            try:
                result = subprocess.run(['taskkill', '/f', '/im', 'python.exe'], 
                                     capture_output=True, text=True, timeout=10)
                if result.returncode == 0:
                    self.log("✅ Tous les processus Python arrêtés (taskkill)")
                else:
                    self.log("⚠️ Erreur taskkill, arrêt manuel")
            except Exception as e:
                self.log(f"⚠️ Erreur arrêt manuel: {e}")
        except Exception as e:
            self.log(f"⚠️ Erreur arrêt main_controller.py: {e}")
        
        # Attendre un peu pour s'assurer que tout est arrêté
        time.sleep(3)
        self.log("✅ Arrêt de main_controller.py terminé")
        
    def apply_update(self, update_data):
        """Appliquer la mise à jour en remplaçant les fichiers existants"""
        try:
            self.log(f"🔄 Application de la mise à jour...")
            
            # Marquer la mise à jour comme appliquée dans l'API
            self.mark_update_applied(update_data['update_id'])
            
            # Créer une sauvegarde des fichiers actuels
            backup_dir = f"backup_{int(time.time())}"
            if not os.path.exists(backup_dir):
                os.makedirs(backup_dir)
            
            self.log(f"💾 Création de sauvegarde dans {backup_dir}/")
            
            # Sauvegarder main_controller.py
            if os.path.exists("main_controller.py"):
                shutil.copy2("main_controller.py", os.path.join(backup_dir, "main_controller.py"))
                self.log(f"📁 Sauvegardé: main_controller.py")
            
            # Sauvegarder le dossier methods
            if os.path.exists("methods"):
                try:
                    methods_backup = os.path.join(backup_dir, "methods")
                    shutil.copytree("methods", methods_backup)
                    self.log(f"📁 Sauvegardé: methods/")
                except Exception as e:
                    self.log(f"⚠️ Erreur sauvegarde methods/: {e}")
            
            # Mettre à jour les fichiers avec le contenu reçu de l'API
            files_to_update = update_data.get('files', [])
            
            # Debug: afficher la structure des données reçues
            self.log(f"🔍 Structure des données reçues: {type(update_data)}")
            self.log(f"🔍 Clés disponibles: {list(update_data.keys())}")
            self.log(f"🔍 Type de 'files': {type(files_to_update)}")
            self.log(f"🔍 Nombre de fichiers: {len(files_to_update)}")
            
            # Vérifier que files_to_update est une liste valide
            if not files_to_update or not isinstance(files_to_update, list):
                self.log(f"⚠️ Aucun fichier à mettre à jour reçu de l'API")
                # Considérer la mise à jour comme réussie même sans fichiers
                self.applied_updates.add(update_data['update_id'])
                self.update_txt_file_status(update_data['update_id'], 'applied')
                return True
            
            updated_files = []
            failed_files = []
            
            for file_info in files_to_update:
                if not isinstance(file_info, dict):
                    self.log(f"⚠️ Fichier invalide (pas un dict): {file_info}")
                    continue
                    
                filename = file_info.get('filename')
                file_content = file_info.get('content')
                file_hash = file_info.get('hash')
                file_size = file_info.get('size', 0)
                
                if not filename:
                    self.log(f"⚠️ Nom de fichier manquant dans: {file_info}")
                    continue
                
                self.log(f"🔍 Traitement du fichier: {filename}")
                self.log(f"   📏 Taille: {file_size} bytes")
                self.log(f"   🔑 Hash: {file_hash}")
                self.log(f"   📄 Contenu présent: {'✅' if file_content else '❌'}")
                
                if file_content and file_hash != 'not_found':
                    try:
                        # Décoder le contenu base64
                        import base64
                        decoded_content = base64.b64decode(file_content).decode('utf-8')
                        
                        # Déterminer le chemin de destination selon la structure du fichier
                        if 'methods' in filename or filename.endswith('_go.go') or filename.endswith('_js.js'):
                            # C'est une méthode, la mettre dans le dossier methods
                            target_path = os.path.join("methods", os.path.basename(filename))
                            os.makedirs("methods", exist_ok=True)
                            self.log(f"📁 Fichier méthode détecté: {filename} -> {target_path}")
                        elif filename == "main_controller.py":
                            # C'est le script principal, le mettre à la racine
                            target_path = filename
                            self.log(f"📁 Script principal détecté: {filename}")
                        else:
                            # Autres fichiers Python, les mettre à la racine
                            target_path = filename
                            self.log(f"📁 Fichier Python détecté: {filename}")
                        
                        # Écrire le nouveau fichier
                        with open(target_path, 'w', encoding='utf-8') as f:
                            f.write(decoded_content)
                        
                        # Vérifier que le fichier a été écrit correctement
                        if os.path.exists(target_path):
                            actual_size = os.path.getsize(target_path)
                            self.log(f"✅ Mis à jour: {target_path} ({actual_size} bytes écrits)")
                            updated_files.append(target_path)
                        else:
                            self.log(f"❌ Fichier {target_path} n'a pas été créé")
                            failed_files.append(target_path)
                        
                    except Exception as e:
                        self.log(f"❌ Erreur mise à jour {filename}: {e}")
                        failed_files.append(filename)
                else:
                    self.log(f"⚠️ Fichier {filename} non disponible dans l'API (contenu: {file_content is not None}, hash: {file_hash})")
                    failed_files.append(filename)
            
            # Résumé de la mise à jour
            self.log(f"📊 RÉSUMÉ DE LA MISE À JOUR:")
            self.log(f"   ✅ Fichiers mis à jour: {len(updated_files)}")
            self.log(f"   ❌ Fichiers échoués: {len(failed_files)}")
            
            if updated_files:
                self.log(f"   📄 Fichiers mis à jour: {', '.join(updated_files)}")
            if failed_files:
                self.log(f"   📄 Fichiers échoués: {', '.join(failed_files)}")
            
            if updated_files:
                self.log(f"🎉 Mise à jour terminée! {len(updated_files)} fichiers mis à jour")
            else:
                self.log(f"⚠️ Aucun fichier mis à jour, mais mise à jour considérée comme appliquée")
            
            # Ajouter l'ID de mise à jour à la liste des mises à jour appliquées
            self.applied_updates.add(update_data['update_id'])
            
            # Mettre à jour le fichier .txt local
            self.update_txt_file_status(update_data['update_id'], 'applied')
            
            return True
                
        except Exception as e:
            self.log(f"❌ Erreur lors de l'application de la mise à jour: {e}")
            return False
            
    def mark_update_applied(self, update_id):
        """Marque la mise à jour comme appliquée dans l'API"""
        try:
            data = {'update_id': update_id}
            response = requests.post(f"{API_URL}?action=apply", data=data, timeout=10, verify=False)
            
            if response.status_code == 200:
                result = response.json()
                if result.get('success'):
                    self.log("✅ Mise à jour marquée comme appliquée dans l'API")
                else:
                    self.log(f"⚠️ Erreur marquage mise à jour API: {result.get('error')}")
            else:
                self.log(f"❌ Erreur HTTP marquage API: {response.status_code}")
                
        except Exception as e:
            self.log(f"❌ Erreur marquage mise à jour API: {e}")
            
    def start_main_controller(self):
        """Démarre main_controller.py"""
        self.log("🚀 Démarrage de main_controller.py...")
        
        try:
            if os.path.exists("main_controller.py"):
                self.main_controller_process = subprocess.Popen([sys.executable, "main_controller.py"])
                self.log(f"✅ main_controller.py démarré (PID: {self.main_controller_process.pid})")
            else:
                self.log("❌ main_controller.py non trouvé")
        except Exception as e:
            self.log(f"❌ Erreur démarrage main_controller.py: {e}")
            
    def check_main_controller_health(self):
        """Vérifie la santé de main_controller.py et le redémarre si nécessaire"""
        if not self.main_controller_process:
            self.log("⚠️ main_controller.py non démarré, démarrage...")
            self.start_main_controller()
            return True
            
        # Vérifier si le processus est toujours en vie
        if self.main_controller_process.poll() is not None:
            self.log(f"🚨 CRASH DÉTECTÉ: main_controller.py s'est arrêté (code: {self.main_controller_process.returncode})")
            self.log("🛡️ SYSTÈME ANTI-CRASH - Redémarrage automatique...")
            
            # Incrémenter le compteur de redémarrages
            self.restart_count += 1
            
            if self.restart_count < self.max_restarts:
                self.log(f"🔄 Tentative de redémarrage #{self.restart_count}/{self.max_restarts}")
                self.log("🔄 Redémarrage immédiat de main_controller.py...")
                
                # Redémarrer immédiatement
                self.start_main_controller()
                self.log("✅ main_controller.py redémarré après crash")
                return True
            else:
                self.log(f"❌ LIMITE DE REDÉMARRAGES ATTEINTE ({self.max_restarts})")
                self.log("🔧 Vérifiez manuellement le fichier main_controller.py")
                return False
                
        return True  # Le processus est en bonne santé
            
    def run_with_anti_crash(self):
        """Fonction principale avec système anti-crash"""
        self.log("🚀 AUTO-UPDATER PYTHON - NEXUS STRESSER DÉMARRÉ AVEC ANTI-CRASH")
        self.log(f"🌐 API: {API_URL}")
        self.log(f"⏱️ Vérification toutes les {UPDATE_CHECK_INTERVAL} secondes")
        self.log(f"💾 Sauvegardes: {BACKUP_DIR}")
        self.log(f"📋 Fichiers .txt: {UPDATE_TXT_DIR}")
        self.log(f"📊 Mises à jour déjà appliquées: {len(self.applied_updates)}")
        self.log("💡 L'API récupère tous les fichiers depuis ./CODEMACHINE/ sur l'hébergeur")
        self.log("🚀 main_controller.py sera lancé pour gérer les attaques")
        self.log("🔄 Mise à jour automatique des méthodes et du script principal")
        self.log("🛡️ SYSTÈME ANTI-CRASH ACTIVÉ - Redémarrage automatique en cas de crash")
        self.log("🔍 SURVEILLANCE EN TEMPS RÉEL - Détection des crashes silencieux")
        self.log("=" * 60)
        
        # Démarrer main_controller.py initialement
        self.start_main_controller()
        
        # Boucle principale de vérification des mises à jour avec anti-crash
        check_count = 0
        while self.is_running and self.restart_count < self.max_restarts:
            try:
                check_count += 1
                self.log(f"🔍 Vérification #{check_count} des mises à jour...")
                
                # 🔍 SURVEILLANCE EN TEMPS RÉEL - Vérifier la santé de main_controller.py
                if not self.check_main_controller_health():
                    self.log("❌ ÉCHEC CRITIQUE - Impossible de maintenir main_controller.py en vie")
                    break
                
                # Vérifier les mises à jour
                update_info = self.check_for_updates()
                
                if update_info:
                    self.log(f"🔄 Mise à jour détectée, arrêt de main_controller.py...")
                    
                    # Arrêter main_controller.py avant la mise à jour
                    self.stop_main_controller()
                    
                    # Appliquer la mise à jour
                    if self.apply_update(update_info):
                        self.log(f"✅ Mise à jour appliquée avec succès!")
                        
                        # Redémarrer main_controller.py après la mise à jour
                        self.log(f"🚀 Redémarrage de main_controller.py...")
                        self.start_main_controller()
                    else:
                        self.log(f"❌ Échec de la mise à jour, redémarrage de main_controller.py...")
                        # Redémarrer main_controller.py même en cas d'échec
                        self.start_main_controller()
                        
                # Attendre avant la prochaine vérification
                self.log(f"⏳ Attente de {UPDATE_CHECK_INTERVAL} secondes avant la prochaine vérification...")
                time.sleep(UPDATE_CHECK_INTERVAL)
                
            except Exception as e:
                self.log(f"❌ ERREUR CRITIQUE DANS LA BOUCLE PRINCIPALE: {e}")
                self.log(f"🛡️ SYSTÈME ANTI-CRASH - Redémarrage automatique...")
                
                # Incrémenter le compteur de redémarrages
                self.restart_count += 1
                
                if self.restart_count < self.max_restarts:
                    self.log(f"🔄 Tentative de redémarrage #{self.restart_count}/{self.max_restarts}")
                    self.log(f"⏳ Redémarrage dans {self.restart_delay} secondes...")
                    
                    # Attendre avant le redémarrage
                    for i in range(self.restart_delay, 0, -1):
                        self.log(f"⏰ Redémarrage dans {i}s...", end="\r")
                        time.sleep(1)
                    print(" " * 50, end="\r")  # Effacer la ligne
                    
                    self.log("🔄 Redémarrage de l'auto-updater...")
                    
                    # Redémarrer main_controller.py
                    self.stop_main_controller()
                    time.sleep(2)
                    self.start_main_controller()
                    
                    self.log("✅ Redémarrage effectué, reprise des opérations...")
                else:
                    self.log(f"❌ LIMITE DE REDÉMARRAGES ATTEINTE ({self.max_restarts})")
                    self.log("🔧 Vérifiez manuellement le fichier auto_updater.py")
                    break
                    
        if self.restart_count >= self.max_restarts:
            self.log("❌ ARRÊT FORCÉ - Trop de redémarrages consécutifs")
            self.log("🔧 Vérifiez les erreurs dans les logs et corrigez le problème")
            
    def run(self):
        """Fonction principale avec gestion des erreurs"""
        try:
            self.run_with_anti_crash()
        except KeyboardInterrupt:
            self.log("\n⚠️ Arrêt demandé par l'utilisateur")
        except Exception as e:
            self.log(f"\n❌ ERREUR FATALE: {e}")
            self.log("🛡️ Tentative de redémarrage automatique...")
            
            if self.restart_count < self.max_restarts:
                self.restart_count += 1
                self.log(f"🔄 Redémarrage automatique #{self.restart_count}/{self.max_restarts}")
                time.sleep(self.restart_delay)
                self.run()  # Récursion pour redémarrer
            else:
                self.log("❌ Trop d'erreurs fatales, arrêt définitif")
                sys.exit(1)
                
    def shutdown(self):
        """Arrête l'auto-updater"""
        self.log("🛑 Arrêt de l'auto-updater...")
        
        self.is_running = False
        self.stop_main_controller()
        
        self.log("✅ Auto-updater arrêté")

def main():
    """Fonction principale avec système anti-crash"""
    print("🚀 AUTO-UPDATER PYTHON - NEXUS STRESSER AVEC ANTI-CRASH")
    print("🛡️ Système de surveillance et redémarrage automatique activé")
    print("=" * 60)
    
    try:
        updater = AutoUpdater()
        updater.run()
    except KeyboardInterrupt:
        print("\n⚠️ Arrêt demandé par l'utilisateur")
    except Exception as e:
        print(f"\n❌ Erreur fatale: {e}")
        print("🛡️ Le système anti-crash tentera de redémarrer automatiquement")
        sys.exit(1)

if __name__ == "__main__":
    main()
