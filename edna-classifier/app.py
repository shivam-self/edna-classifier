#!/usr/bin/env python3
"""
eDNA Species Classifier Web Application
Simple, beginner-friendly implementation for SIH 2025

Just run: python app.py
Then open: http://localhost:5000
"""

from flask import Flask, render_template, request, redirect, url_for, send_file, flash
import os
import pandas as pd
from werkzeug.utils import secure_filename
import json
from datetime import datetime

# Initialize Flask app
app = Flask(__name__)
app.secret_key = 'your-secret-key-here'  # Change this in production
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Create necessary directories
os.makedirs('uploads', exist_ok=True)
os.makedirs('results', exist_ok=True)
os.makedirs('templates', exist_ok=True)
os.makedirs('static', exist_ok=True)

# Simple DNA sequence classifier (embedded in the app)
class SimpleDNAClassifier:
    def __init__(self):
        # Reference database (embedded for simplicity)
        self.reference_db = {
            'Thunnus_albacares|Scombridae|Yellowfin Tuna|Pelagic': 
                'ATGGCACCCGGCTCGAGCTACTGGTCAACAAGATCCTATGATGGTCAGTGCCGAGAACTGCTCGATGACGAAGAAGAGGGTCT',
            'Gadus_morhua|Gadidae|Atlantic Cod|Demersal': 
                'ATGGCACCTGGTTCAAGTCACTGGTCAACAAGATCCTCTGATGGTTAGTGCCGAGAACTGCTCGATGACGAAGAAGAGGGTTT',
            'Scomber_scombrus|Scombridae|Atlantic Mackerel|Pelagic': 
                'ATGGCACCAGGCTCGAGTTACTGGTCAACAAGATCCTATGATGGTCAGTGCCGAGAACTGCTCGATGACGAAGAAGAGGGTCA',
            'Pleuronectes_platessa|Pleuronectidae|European Plaice|Benthic': 
                'ATGGCACCTGGTTCGAGTTACTGGTCAACAAGATCCTCTGATGGTTAGTGCCGAGAACTGCTCGATGACGAAGAAGAGGGTCG',
            'Salmo_salar|Salmonidae|Atlantic Salmon|Anadromous': 
                'ATGGCACCTGGTTCGAGCTACTGGTCAACAAGATCCTCTGATGGTTAGTGCCGAGAACTGCTCGATGACGAAGAAGAGGGTAG',
            'Clupea_harengus|Clupeidae|Atlantic Herring|Pelagic': 
                'ATGGCACCAGGCTCGAGTTACTGGTCAACAAGATCCTATGATGGTCAGTGCCGAGAACTGCTCGATGACGAAGAAGAGGGTCC',
            'Sebastes_norvegicus|Sebastidae|Golden Redfish|Demersal': 
                'ATGGCACCTGGCTCGAGCTACTGGTCAACAAGATCCTCTGATGGTTAGTGCCGAGAACTGCTCGATGACGAAGAAGAGGGTCG',
            'Lophius_piscatorius|Lophiidae|Monkfish|Benthic': 
                'ATGGCACCAGGTTCGAGTTACTGGTCAACAAGATCCTCTGATGGTTAGTGCCGAGAACTGCTCGATGACGAAGAAGAGGGTCT'
        }
        self.identity_threshold = 97.0

    def calculate_identity(self, seq1, seq2):
        """Calculate how similar two DNA sequences are (percentage)"""
        if len(seq1) != len(seq2):
            return 0.0
        matches = sum(1 for a, b in zip(seq1, seq2) if a == b)
        return (matches / len(seq1)) * 100

    def classify_sequence(self, query_sequence):
        """Identify what species a DNA sequence belongs to"""
        best_match = None
        best_identity = 0.0
        for ref_header, ref_sequence in self.reference_db.items():
            identity = self.calculate_identity(query_sequence, ref_sequence)
            if identity > best_identity:
                best_identity = identity
                best_match = ref_header

        if best_match:
            parts = best_match.split('|')
            species = parts[0]
            family = parts[1]
            common_name = parts[2]
            habitat = parts[3]
            if best_identity >= 99.0:
                confidence = 5
                status = "High confidence match"
            elif best_identity >= self.identity_threshold:
                confidence = 4
                status = "Good match"
            elif best_identity >= 90.0:
                confidence = 2
                status = "Potential match"
            else:
                confidence = 1
                status = "Poor match - POSSIBLE NEW SPECIES!"

            return {
                'species': species.replace('_', ' '),
                'family': family,
                'common_name': common_name,
                'habitat': habitat,
                'identity_percent': round(best_identity, 2),
                'confidence_score': confidence,
                'status': status
            }

        return {
            'species': 'Unknown',
            'family': 'Unknown',
            'common_name': 'Unknown',
            'habitat': 'Unknown',
            'identity_percent': 0.0,
            'confidence_score': 0,
            'status': 'NO MATCH - POTENTIAL NEW SPECIES!'
        }

    def process_fasta_file(self, filepath):
        """Process a FASTA file and classify all sequences"""
        results = []
        try:
            with open(filepath, 'r') as f:
                current_id = None
                current_seq = ""
                for line in f:
                    line = line.strip()
                    if line.startswith('>'):
                        if current_id and current_seq:
                            result = self.classify_sequence(current_seq)
                            result['sequence_id'] = current_id
                            result['sequence'] = current_seq
                            results.append(result)
                        current_id = line[1:]
                        current_seq = ""
                    elif line:
                        current_seq += line.upper()
                if current_id and current_seq:
                    result = self.classify_sequence(current_seq)
                    result['sequence_id'] = current_id
                    result['sequence'] = current_seq
                    results.append(result)
        except Exception as e:
            print(f"Error processing file: {e}")
        return results

# Initialize classifier
classifier = SimpleDNAClassifier()

@app.route('/')
def home():
    return render_template('upload.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        flash('No file selected!')
        return redirect(request.url)
    file = request.files['file']
    if file.filename == '':
        flash('No file selected!')
        return redirect(request.url)
    if file:
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        try:
            results = classifier.process_fasta_file(filepath)
            if not results:
                flash("No sequences found in file. Make sure it's a valid FASTA file.")
                return redirect(url_for('home'))
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            results_filename = f'results_{timestamp}.json'
            results_path = os.path.join('results', results_filename)
            with open(results_path, 'w') as f:
                json.dump(results, f, indent=2)
            return render_template('results.html', results=results, filename=filename, results_file=results_filename)
        except Exception as e:
            flash(f'Error processing file: {str(e)}')
            return redirect(url_for('home'))

@app.route('/download/<filename>')
def download_results(filename):
    try:
        filepath = os.path.join('results', filename)
        with open(filepath, 'r') as f:
            results = json.load(f)
        df = pd.DataFrame(results)
        csv_filename = filename.replace('.json', '.csv')
        csv_path = os.path.join('results', csv_filename)
        df.to_csv(csv_path, index=False)
        return send_file(csv_path, as_attachment=True)
    except Exception as e:
        flash(f'Error downloading file: {str(e)}')
        return redirect(url_for('home'))

@app.route('/demo')
def demo():
    sample_results = [
        {'sequence_id': 'Sample_001', 'species': 'Thunnus albacares', 'common_name': 'Yellowfin Tuna', 'family': 'Scombridae', 'habitat': 'Pelagic', 'identity_percent': 100.0, 'confidence_score': 5, 'status': 'High confidence match'},
        {'sequence_id': 'Sample_002', 'species': 'Unknown', 'common_name': 'Unknown', 'family': 'Unknown', 'habitat': 'Unknown', 'identity_percent': 85.3, 'confidence_score': 1, 'status': 'POSSIBLE NEW SPECIES!'}
    ]
    return render_template('results.html', results=sample_results, filename='Demo Data', results_file=None)

if __name__ == '__main__':
    print("🧬 Starting eDNA Species Classifier...")
    print("📱 Open your browser and go to: http://localhost:5000")
    print("🔬 Upload FASTA files to identify marine species!")
    app.run(debug=True, host='0.0.0.0', port=5000)
 