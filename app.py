import os
import tempfile

import streamlit as st

from src.ocr_processor_v2 import process_image_v2
from src.extract_and_match import extract_and_match_from_text
from src.food.food_analyzer import (
    process_food_image,
    process_food_text,
)


# ==================================================
# PAGE CONFIG
# ==================================================

st.set_page_config(
    page_title="Cosmore+",
    page_icon="🧴",
    layout="wide",
)


# ==================================================
# HEADER
# ==================================================

st.title("COSMORE+")

st.write(
    "Ingredient intelligence across skincare and food additives."
)

st.markdown("---")


# ==================================================
# MAIN DOMAIN TABS
# ==================================================

skin_tab, food_tab = st.tabs(
    [
        "🧴 Skin",
        "🍴 Food Additives",
    ]
)


# ==================================================
# SKIN TAB
# ==================================================

with skin_tab:

    st.subheader(
        "🧴 Cosmetic Ingredient Scanner"
    )

    st.write(
        "Upload a cosmetic label, take a photo, "
        "or paste an ingredient list."
    )

    input_method = st.radio(
        "Input Method",
        [
            "📁 Upload Image",
            "📷 Take Photo",
            "📝 Paste Ingredients",
        ],
        horizontal=True,
        key="skin_input_method",
    )

    uploaded_file = None
    camera_image = None
    ingredient_text = ""

    st.markdown("---")

    # ----------------------------------------------
    # INPUT
    # ----------------------------------------------

    if input_method == "📁 Upload Image":

        uploaded_file = st.file_uploader(
            "Upload ingredient label",
            type=[
                "png",
                "jpg",
                "jpeg",
            ],
            key="skin_upload",
        )

    elif input_method == "📷 Take Photo":

        camera_image = st.camera_input(
            "Take a photo of the ingredient label",
            key="skin_camera",
        )

    else:

        ingredient_text = st.text_area(
            "Paste ingredient list",
            height=220,
            placeholder=(
                "Water, Glycerin, Niacinamide, "
                "Panthenol, Sodium Hyaluronate..."
            ),
            key="skin_text",
        )

    # ----------------------------------------------
    # SCAN
    # ----------------------------------------------

    scan_skin = st.button(
        "🔍 Analyze Skin Ingredients",
        type="primary",
        use_container_width=True,
        key="scan_skin",
    )

    if scan_skin:

        if (
            uploaded_file is None
            and camera_image is None
            and not ingredient_text.strip()
        ):

            st.warning(
                "Please upload an image, take a photo, "
                "or paste an ingredient list."
            )

            st.stop()

        temp_path = None

        try:

            with st.spinner(
                "Analyzing cosmetic ingredients..."
            ):

                # ----------------------------------
                # PASTE
                # ----------------------------------

                if ingredient_text.strip():

                    df = extract_and_match_from_text(
                        ingredient_text
                    )

                # ----------------------------------
                # CAMERA / UPLOAD
                # ----------------------------------

                else:

                    image_source = (
                        camera_image
                        if camera_image is not None
                        else uploaded_file
                    )

                    with tempfile.NamedTemporaryFile(
                        delete=False,
                        suffix=".png",
                    ) as tmp:

                        tmp.write(
                            image_source.getbuffer()
                        )

                        temp_path = tmp.name

                    df = process_image_v2(
                        temp_path
                    )

            # --------------------------------------
            # CLEANUP
            # --------------------------------------

        finally:

            if (
                temp_path is not None
                and os.path.exists(temp_path)
            ):

                os.unlink(temp_path)

        # ------------------------------------------
        # RESULTS
        # ------------------------------------------

        if df.empty:

            st.error(
                "No ingredients could be identified."
            )

            st.stop()

        display_df = df[
            [
                "Matched Name",
                "Family",
                "Rating",
                "Description",
                "Score",
            ]
        ].copy()

        display_df = display_df.dropna(
            subset=[
                "Matched Name"
            ]
        )

        display_df = display_df.drop_duplicates(
            subset=[
                "Matched Name"
            ]
        )

        display_df["Score"] = (
            display_df["Score"]
            .fillna(0)
            .round(1)
        )

        rating_map = {

            "best": "🟢 Best",
            "good": "🟡 Good",
            "average": "🟠 Average",
            "poor": "🔴 Poor",
        }

        display_df["Rating"] = (

            display_df["Rating"]

            .fillna("not rated")

            .astype(str)

            .str.lower()

            .map(rating_map)

            .fillna("⚪ Not Rated")
        )

        best_count = (
            display_df["Rating"]
            .str.contains(
                "Best",
                na=False,
            )
            .sum()
        )

        good_count = (
            display_df["Rating"]
            .str.contains(
                "Good",
                na=False,
            )
            .sum()
        )

        poor_count = (
            display_df["Rating"]
            .str.contains(
                "Poor",
                na=False,
            )
            .sum()
        )

        average_count = (
            display_df["Rating"]
            .str.contains(
                "Average",
                na=False,
            )
            .sum()
        )

        product_score = max(
            0,
            100
            - int(poor_count) * 12
            - int(average_count) * 5,
        )

        st.success(
            f"Recovered {len(display_df)} ingredients"
        )

        # ------------------------------------------
        # METRICS
        # ------------------------------------------

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Ingredients",
            len(display_df),
        )

        col2.metric(
            "Best Rated",
            int(best_count),
        )

        col3.metric(
            "Good Rated",
            int(good_count),
        )

        col4.metric(
            "Overall Score",
            f"{product_score}/100",
        )

        # ------------------------------------------
        # SUMMARY
        # ------------------------------------------

        st.markdown("---")

        st.subheader(
            "🤖 AI Product Summary"
        )

        family_counts = (
            display_df["Family"]
            .fillna("Other")
            .value_counts()
        )

        if best_count >= 5:

            st.success(
                "🟢 Rich in highly-rated ingredients."
            )

        elif best_count >= 2:

            st.success(
                "🟡 Contains several beneficial ingredients."
            )

        else:

            st.warning(
                "Limited number of highly-rated ingredients."
            )

        if family_counts.get(
            "Humectant",
            0,
        ) >= 2:

            st.success(
                "💧 Good hydration support."
            )

        if family_counts.get(
            "Peptide",
            0,
        ) >= 1:

            st.info(
                "🧬 Peptides detected."
            )

        if family_counts.get(
            "Botanical Extract",
            0,
        ) >= 2:

            st.info(
                "🌿 Rich in botanical extracts."
            )

        if family_counts.get(
            "Silicone",
            0,
        ) >= 1:

            st.info(
                "✨ Silicone-based formulation."
            )

        if family_counts.get(
            "Fragrance",
            0,
        ) == 0:

            st.success(
                "✅ No fragrance ingredients detected."
            )

        # ------------------------------------------
        # FAMILY DISTRIBUTION
        # ------------------------------------------

        st.markdown("---")

        st.subheader(
            "🧬 Ingredient Family Distribution"
        )

        st.bar_chart(
            family_counts
        )

        # ------------------------------------------
        # TOP INGREDIENTS
        # ------------------------------------------

        st.markdown("---")

        st.subheader(
            "⭐ Top Ingredients"
        )

        for _, row in display_df.head(
            5
        ).iterrows():

            st.markdown(
                f"### {row['Matched Name']}"
            )

            st.write(
                f"**Family:** {row['Family']}"
            )

            st.write(
                f"**Rating:** {row['Rating']}"
            )

            description = str(
                row["Description"]
            )

            if len(description) > 220:

                description = (
                    description[:220]
                    + "..."
                )

            st.write(
                description
            )

            st.markdown("---")

        # ------------------------------------------
        # DOWNLOAD
        # ------------------------------------------

        st.download_button(
            "📥 Download Skin Results",
            display_df.to_csv(
                index=False
            ),
            "cosmore_skin_results.csv",
            "text/csv",
            key="download_skin",
        )

        # ------------------------------------------
        # TABLE
        # ------------------------------------------

        st.subheader(
            "📋 Full Skin Results"
        )

        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
        )


# ==================================================
# FOOD ADDITIVE TAB
# ==================================================

with food_tab:

    st.subheader(
        "🍴 Food Additive Scanner"
    )

    st.write(
        "Analyze food additive information "
        "By Uploading a label, taking a photo, or pasting an ingredient list."
    )

    food_input_method = st.radio(
        "Input Method",
        [
            "📁 Upload Image",
            "📷 Take Photo",
            "📝 Paste Ingredients",
        ],
        horizontal=True,
        key="food_input_method",
    )

    food_uploaded_file = None
    food_camera_image = None
    food_text = ""

    st.markdown("---")

    # ----------------------------------------------
    # INPUT
    # ----------------------------------------------

    if (
        food_input_method
        == "📁 Upload Image"
    ):

        food_uploaded_file = st.file_uploader(
            "Upload food ingredient label",
            type=[
                "png",
                "jpg",
                "jpeg",
            ],
            key="food_upload",
        )

    elif (
        food_input_method
        == "📷 Take Photo"
    ):

        food_camera_image = st.camera_input(
            "Take a photo of the food ingredient label",
            key="food_camera",
        )

    else:

        food_text = st.text_area(
            "Paste food ingredient list",
            height=220,
            placeholder=(
                "Example:\n"
                "Flavour enhancers (E621, E635), "
                "antioxidants (E304, E307b), "
                "soy lecithin"
            ),
            key="food_text",
        )

    # ----------------------------------------------
    # ANALYZE
    # ----------------------------------------------

    analyze_food = st.button(
        "🔍 Analyze Food Additives",
        type="primary",
        use_container_width=True,
        key="analyze_food",
    )

    if analyze_food:

        if (
            food_uploaded_file is None
            and food_camera_image is None
            and not food_text.strip()
        ):

            st.warning(
                "Please upload an image, take a photo, "
                "or paste a food ingredient list."
            )

            st.stop()

        temp_path = None

        try:

            with st.spinner(
                "Analyzing food additives..."
            ):

                # ----------------------------------
                # PASTE
                # ----------------------------------

                if food_text.strip():

                    result = process_food_text(
                        food_text
                    )

                    ocr_text = food_text

                    ocr_variant = (
                        "Text input"
                    )

                # ----------------------------------
                # IMAGE
                # ----------------------------------

                else:

                    image_source = (
                        food_camera_image
                        if food_camera_image
                        is not None
                        else food_uploaded_file
                    )

                    with tempfile.NamedTemporaryFile(
                        delete=False,
                        suffix=".jpg",
                    ) as tmp:

                        tmp.write(
                            image_source.getbuffer()
                        )

                        temp_path = tmp.name

                    (
                        result,
                        ocr_text,
                        ocr_variant,
                    ) = process_food_image(
                        temp_path
                    )

        finally:

            if (
                temp_path is not None
                and os.path.exists(temp_path)
            ):

                os.unlink(temp_path)

        # ------------------------------------------
        # RESULTS
        # ------------------------------------------

        st.success(
            f"Identified {len(result)} food additives"
        )

        st.metric(
            "Additives Identified",
            len(result),
        )

        with st.expander(
            "🔎 View extracted text"
        ):

            st.text(
                ocr_text
            )

        if result.empty:

            st.info(
                "No food additives could be confidently identified. "
                "Try a clearer image or enter an E-number/additive name manually."
            )

        else:

            # --------------------------------------
            # SAFETY BREAKDOWN
            # --------------------------------------

            low_concern = (
                result["Safety Status"]
                .astype(str)
                .str.contains(
                    "Low Concern",
                    case=False,
                    na=False,
                )
                .sum()
            )

            moderate_concern = (
                result["Safety Status"]
                .astype(str)
                .str.contains(
                    "Moderate",
                    case=False,
                    na=False,
                )
                .sum()
            )

            high_concern = (
                result["Safety Status"]
                .astype(str)
                .str.contains(
                    "High",
                    case=False,
                    na=False,
                )
                .sum()
            )

            col1, col2, col3 = st.columns(
                3
            )

            col1.metric(
                "🟢 Low Concern",
                int(low_concern),
            )

            col2.metric(
                "🟡 Moderate Concern",
                int(moderate_concern),
            )

            col3.metric(
                "🔴 High Concern",
                int(high_concern),
            )

            st.markdown("---")

            # --------------------------------------
            # ADDITIVE CARDS
            # --------------------------------------

            st.subheader(
                "🧪 Identified Additives"
            )

            for _, row in result.iterrows():

                with st.container():

                    st.markdown(
                        f"### {row['Additive']}"
                    )

                    st.write(
                        f"**INS:** {row['INS']}"
                    )

                    st.write(
                        f"**Function:** {row['Function']}"
                    )

                    st.write(
                        f"**Safety Status:** "
                        f"{row['Safety Status']}"
                    )

                    st.write(
                        f"**EU (EFSA):** "
                        f"{row['EU (EFSA)']}"
                    )

                    st.write(
                        f"**India (FSSAI):** "
                        f"{row['India (FSSAI)']}"
                    )

                    st.write(
                        f"**US (FDA):** "
                        f"{row['US (FDA)']}"
                    )

                    description = str(
                        row["Description"]
                    )

                    if len(description) > 220:

                        description = (
                            description[:220]
                            + "..."
                        )

                    st.caption(
                        description
                    )

                    st.markdown(
                        "---"
                    )

            # --------------------------------------
            # DOWNLOAD
            # --------------------------------------

            st.download_button(
                "📥 Download Food Additive Results",
                result.to_csv(
                    index=False
                ),
                "cosmore_food_additive_results.csv",
                "text/csv",
                key="download_food",
            )

            # --------------------------------------
            # TABLE
            # --------------------------------------

            st.subheader(
                "📋 Full Additive Results"
            )

            st.dataframe(
                result,
                use_container_width=True,
                hide_index=True,
            )