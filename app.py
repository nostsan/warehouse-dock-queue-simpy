import streamlit as st
import simpy
import random
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# Konfigurasi Halaman
st.set_page_config(
    page_title="Simulasi Sistem Logistik SimPy — TA-14",
    page_icon="🚚",
    layout="wide"
)

# Header Utama
st.title("🚚 Simulasi Sistem Antrean Bongkar Muat Truk (SimPy DES)")
st.markdown(
    """
    **Tugas Akhir 14 (TA-14) — Praktikum Pemodelan dan Simulasi**  
    **Mahasiswa:** Rian Surya (`301240058` — Kelas 5C, Teknik Informatika, Universitas Bale Bandung)  
    **Dosen Pengampu:** Mohammad Bayu Anggara, S.Kom., M.Kom.  
    **Studi Kasus (Lanjutan TP-14):** *Regional Distribution Center Loading Dock*
    """
)
st.divider()

# Sidebar Parameter Simulasi
st.sidebar.header("⚙️ Parameter Simulasi")
sim_time = st.sidebar.slider("Durasi Simulasi (Menit)", min_value=200, max_value=3000, value=1000, step=100)
mean_interarrival = st.sidebar.number_input("Rata-rata Antar-Kedatangan Truk (Menit)", min_value=1.0, max_value=60.0, value=10.0, step=0.5)
min_service = st.sidebar.number_input("Durasi Bongkar Muat Minimum (Menit)", min_value=1.0, max_value=60.0, value=8.0, step=0.5)
max_service = st.sidebar.number_input("Durasi Bongkar Muat Maksimum (Menit)", min_value=min_service, max_value=120.0, value=max(16.0, min_service), step=0.5)
random_seed = st.sidebar.number_input("Random Seed", min_value=1, max_value=9999, value=42, step=1)

st.sidebar.subheader("🏗️ Kapasitas Loading Dock")
docks_a = st.sidebar.number_input("Skenario A — Baseline (Jumlah Dock)", min_value=1, max_value=10, value=1, step=1)
docks_b = st.sidebar.number_input("Skenario B — Perbaikan (Jumlah Dock)", min_value=1, max_value=10, value=2, step=1)


def run_logistics_simulation(num_docks: int, sim_duration: int, mean_arr: float, min_srv: float, max_srv: float, seed: int):
    random.seed(seed)
    np.random.seed(seed)

    env = simpy.Environment()
    dock = simpy.Resource(env, capacity=num_docks)

    records = []
    active_services = []
    queue_timeline = []

    def truck_process(env, truck_id):
        arrival_time = env.now
        q_len_arrival = len(dock.queue)

        with dock.request() as req:
            yield req
            start_service = env.now
            waiting_time = start_service - arrival_time

            service_duration = random.uniform(min_srv, max_srv)
            active_services.append((start_service, start_service + service_duration))
            yield env.timeout(service_duration)

            finish_service = env.now
            system_time = finish_service - arrival_time

            records.append({
                "truck_id": truck_id,
                "arrival_time": round(arrival_time, 2),
                "start_service": round(start_service, 2),
                "finish_service": round(finish_service, 2),
                "waiting_time": round(waiting_time, 2),
                "service_duration": round(service_duration, 2),
                "system_time": round(system_time, 2),
                "queue_on_arrival": q_len_arrival
            })

    def truck_generator(env):
        i = 0
        while True:
            i += 1
            env.process(truck_process(env, f"Truk-{i:03d}"))
            inter_arrival = random.expovariate(1.0 / mean_arr)
            yield env.timeout(inter_arrival)

    def queue_monitor(env, interval=5.0):
        while True:
            queue_timeline.append({
                "time": env.now,
                "queue_length": len(dock.queue),
                "in_service": dock.count,
                "total_in_system": len(dock.queue) + dock.count
            })
            yield env.timeout(interval)

    env.process(truck_generator(env))
    env.process(queue_monitor(env, interval=5.0))
    env.run(until=sim_duration)

    df_log = pd.DataFrame(records)
    df_timeline = pd.DataFrame(queue_timeline)
    total_busy = sum(max(0.0, min(e, sim_duration) - min(s, sim_duration)) for s, e in active_services)
    utilization = (total_busy / (num_docks * sim_duration)) * 100.0 if sim_duration > 0 else 0.0

    return df_log, df_timeline, utilization, len(dock.queue)


# Eksekusi Simulasi
df_A, tl_A, util_A, rem_A = run_logistics_simulation(
    docks_a, sim_time, mean_interarrival, min_service, max_service, random_seed
)
df_B, tl_B, util_B, rem_B = run_logistics_simulation(
    docks_b, sim_time, mean_interarrival, min_service, max_service, random_seed
)

if df_A.empty or df_B.empty:
    st.warning("Belum ada truk yang selesai dilayani pada durasi simulasi ini. Perbesar Durasi Simulasi.")
    st.stop()

# Metrik Utama
mean_wait_A = df_A["waiting_time"].mean()
mean_wait_B = df_B["waiting_time"].mean()
wait_diff_pct = ((mean_wait_B - mean_wait_A) / mean_wait_A * 100.0) if mean_wait_A > 0 else 0.0

max_wait_A = df_A["waiting_time"].max()
max_wait_B = df_B["waiting_time"].max()

mean_sys_A = df_A["system_time"].mean()
mean_sys_B = df_B["system_time"].mean()

mean_q_A = tl_A["queue_length"].mean()
mean_q_B = tl_B["queue_length"].mean()
peak_q_A = int(tl_A["queue_length"].max())
peak_q_B = int(tl_B["queue_length"].max())

st.subheader("📊 Ringkasan Perbandingan Kinerja (What-If Analysis)")
col1, col2, col3, col4 = st.columns(4)
col1.metric(
    label=f"Rata-rata Tunggu (Skenario B vs A)",
    value=f"{mean_wait_B:.2f} mnt",
    delta=f"{wait_diff_pct:.2f}% (dari {mean_wait_A:.2f} mnt)",
    delta_color="inverse"
)
col2.metric(
    label="Truk Selesai Dilayani (Skenario B)",
    value=f"{len(df_B)} truk",
    delta=f"{len(df_B) - len(df_A):+d} truk (vs {len(df_A)} truk)"
)
col3.metric(
    label="Puncak Antrean (Skenario B)",
    value=f"{peak_q_B} truk",
    delta=f"{peak_q_B - peak_q_A:+d} truk (vs {peak_q_A} truk)",
    delta_color="inverse"
)
col4.metric(
    label="Utilisasi Server (Skenario B)",
    value=f"{util_B:.2f}%",
    delta=f"{util_B - util_A:+.2f}% (vs {util_A:.2f}%)",
    delta_color="off"
)

# Tabel Perbandingan Lengkap
summary_df = pd.DataFrame({
    "Indikator Kinerja": [
        "Jumlah Loading Dock",
        "Total Truk Selesai Dilayani",
        "Sisa Truk Mengantre di Akhir Simulasi",
        "Rata-rata Waktu Tunggu (Menit)",
        "Median Waktu Tunggu (Menit)",
        "Waktu Tunggu Maksimum (Menit)",
        "Rata-rata Total Waktu di Sistem (Menit)",
        "Rata-rata Panjang Antrean (Unit)",
        "Puncak Panjang Antrean (Unit)",
        "Tingkat Utilisasi Server (%)"
    ],
    f"Skenario A ({docks_a} Dock)": [
        f"{docks_a} dock",
        f"{len(df_A)} truk",
        f"{rem_A} truk",
        f"{mean_wait_A:.2f}",
        f"{df_A['waiting_time'].median():.2f}",
        f"{max_wait_A:.2f}",
        f"{mean_sys_A:.2f}",
        f"{mean_q_A:.2f}",
        f"{peak_q_A} truk",
        f"{util_A:.2f}%"
    ],
    f"Skenario B ({docks_b} Dock)": [
        f"{docks_b} dock",
        f"{len(df_B)} truk",
        f"{rem_B} truk",
        f"{mean_wait_B:.2f}",
        f"{df_B['waiting_time'].median():.2f}",
        f"{max_wait_B:.2f}",
        f"{mean_sys_B:.2f}",
        f"{mean_q_B:.2f}",
        f"{peak_q_B} truk",
        f"{util_B:.2f}%"
    ]
})
st.dataframe(summary_df, use_container_width=True, hide_index=True)

# Visualisasi Grafik
st.subheader("📈 Visualisasi Dinamika Antrean & Distribusi Waktu Tunggu")
tab1, tab2, tab3 = st.tabs([
    "1. Histogram Waktu Tunggu",
    "2. Line Chart Jumlah Antrean",
    "3. Perbandingan Waktu & Utilisasi"
])

with tab1:
    fig1, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    axes[0].hist(df_A["waiting_time"], bins=14, color="#D9534F", edgecolor="white")
    axes[0].axvline(mean_wait_A, color="#1E3A5F", linestyle="--", linewidth=2, label=f"Mean: {mean_wait_A:.2f} mnt")
    axes[0].set_title(f"Skenario A: Baseline ({docks_a} Dock)")
    axes[0].set_xlabel("Waktu Tunggu (Menit)")
    axes[0].set_ylabel("Frekuensi (Jumlah Truk)")
    axes[0].grid(axis="y", alpha=0.3)
    axes[0].legend()

    axes[1].hist(df_B["waiting_time"], bins=12, color="#0D9488", edgecolor="white")
    axes[1].axvline(mean_wait_B, color="#1E3A5F", linestyle="--", linewidth=2, label=f"Mean: {mean_wait_B:.2f} mnt")
    axes[1].set_title(f"Skenario B: Perbaikan ({docks_b} Dock)")
    axes[1].set_xlabel("Waktu Tunggu (Menit)")
    axes[1].set_ylabel("Frekuensi (Jumlah Truk)")
    axes[1].grid(axis="y", alpha=0.3)
    axes[1].legend()
    plt.tight_layout()
    st.pyplot(fig1)

with tab2:
    fig2, ax2 = plt.subplots(figsize=(12, 4.5))
    ax2.plot(tl_A["time"], tl_A["queue_length"], color="#D9534F", linewidth=2, label=f"Skenario A ({docks_a} Dock)")
    ax2.plot(tl_B["time"], tl_B["queue_length"], color="#0D9488", linewidth=2, label=f"Skenario B ({docks_b} Dock)")
    ax2.set_title(f"Dinamika Jumlah Truk dalam Antrean (0 - {sim_time} Menit)")
    ax2.set_xlabel("Waktu Simulasi (Menit)")
    ax2.set_ylabel("Jumlah Truk Mengantre (Unit)")
    ax2.grid(True, alpha=0.35)
    ax2.legend()
    plt.tight_layout()
    st.pyplot(fig2)

with tab3:
    fig3, (ax3a, ax3b) = plt.subplots(1, 2, figsize=(12, 4.5))
    metrics_labels = ["Rata-rata Tunggu", "Tunggu Maksimum", "Rata-rata di Sistem"]
    vals_a = [mean_wait_A, max_wait_A, mean_sys_A]
    vals_b = [mean_wait_B, max_wait_B, mean_sys_B]
    x = np.arange(len(metrics_labels))
    width = 0.35

    ax3a.bar(x - width / 2, vals_a, width, label=f"Skenario A ({docks_a} Dock)", color="#D9534F")
    ax3a.bar(x + width / 2, vals_b, width, label=f"Skenario B ({docks_b} Dock)", color="#0D9488")
    ax3a.set_xticks(x)
    ax3a.set_xticklabels(metrics_labels)
    ax3a.set_ylabel("Durasi (Menit)")
    ax3a.set_title("Perbandingan Metrik Waktu Layanan")
    ax3a.grid(axis="y", alpha=0.3)
    ax3a.legend()

    bars = ax3b.bar([f"Skenario A\n({docks_a} Dock)", f"Skenario B\n({docks_b} Dock)"], [util_A, util_B], color=["#D9534F", "#0D9488"], width=0.5)
    ax3b.axhline(80, color="#64748B", linestyle="--", linewidth=1.2, label="Batas Atas Zona Ideal (80%)")
    ax3b.set_ylim(0, 115)
    ax3b.set_ylabel("Utilisasi Server (%)")
    ax3b.set_title("Tingkat Kesibukan Loading Dock")
    ax3b.grid(axis="y", alpha=0.3)
    ax3b.legend()
    for bar in bars:
        h = bar.get_height()
        ax3b.text(bar.get_x() + bar.get_width() / 2, h + 2, f"{h:.2f}%", ha="center", fontweight="bold")
    plt.tight_layout()
    st.pyplot(fig3)

# Rekomendasi Otomatis
st.subheader("💡 Evaluasi & Rekomendasi Manajerial")
if mean_wait_B < mean_wait_A:
    st.success(
        f"Penambahan kapasitas dari **{docks_a} dock** menjadi **{docks_b} dock** menurunkan rata-rata waktu tunggu sebesar "
        f"**{abs(wait_diff_pct):.2f}%** (dari **{mean_wait_A:.2f} menit** menjadi **{mean_wait_B:.2f} menit**) "
        f"serta menekan puncak antrean dari **{peak_q_A} truk** menjadi **{peak_q_B} truk**."
    )
else:
    st.info("Ubah jumlah dock pada Skenario B di panel kiri untuk membandingkan dampak penambahan kapasitas fasilitas.")

# Eksplorasi Event Log & Unduh CSV
st.subheader("🗂️ Event Log Hasil Simulasi (DataFrame)")
log_col1, log_col2 = st.columns(2)
with log_col1:
    st.markdown(f"**Event Log Skenario A ({docks_a} Dock)**")
    st.dataframe(df_A, use_container_width=True, height=260)
    st.download_button(
        label="⬇️ Unduh CSV Skenario A",
        data=df_A.to_csv(index=False).encode("utf-8"),
        file_name="event_log_skenario_A.csv",
        mime="text/csv"
    )

with log_col2:
    st.markdown(f"**Event Log Skenario B ({docks_b} Dock)**")
    st.dataframe(df_B, use_container_width=True, height=260)
    st.download_button(
        label="⬇️ Unduh CSV Skenario B",
        data=df_B.to_csv(index=False).encode("utf-8"),
        file_name="event_log_skenario_B.csv",
        mime="text/csv"
    )
