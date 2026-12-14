"""Dashboard Pemantauan Kemacetan - Flask.  Jalankan: python app.py"""
import json
from flask import Flask, render_template, request, jsonify
from plotly.utils import PlotlyJSONEncoder
from analysis import build, load_data

app = Flask(__name__)


@app.route("/")
def index():
    _, _, ruas = load_data()
    return render_template("dashboard.html", ruas=ruas.to_dict("records"))


@app.route("/api/dashboard")
def api_dashboard():
    jam_awal = request.args.get("jam_awal", 0, type=int)
    jam_akhir = request.args.get("jam_akhir", 23, type=int)
    ruas_ids = [int(x) for x in request.args.get("ruas", "").split(",") if x.strip().isdigit()]
    hasil = build(min(jam_awal, jam_akhir), max(jam_awal, jam_akhir), ruas_ids or None)
    # PlotlyJSONEncoder menangani array numpy / datetime pada figure
    return app.response_class(json.dumps(hasil, cls=PlotlyJSONEncoder), mimetype="application/json")


@app.errorhandler(Exception)
def galat(e):
    app.logger.exception(e)
    return jsonify(error=str(e)), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)
