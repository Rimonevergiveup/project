


Project Title: A Flutter-Based Integrated Platform for Lost & Found Persons
 
Contents
1.	Motivation.
2.	Introduction.
3.	Background Study.
4.	Proposed Tools/Technology.
5.	Cost Benefit Analysis.
6.	Proposed Workflow Diagram.
7.	Societal Impacts.
8.	Green Computing.
9.	Work Division & Time Management.
10.	Conclusion.
11.	References.
 
Motivation



Every year, many people especially children, elderly individuals and mentally vulnerable persons go missing. Families usually depend on Facebook posts, posters or newspaper ads to search for them. These methods are:

Unstructured Time-consuming
Emotionally exhausting Technologically inefficient

Our motivation is to create a centralized, intelligent, and reliable digital platform that increases the chance of finding missing persons faster and reduces the suffering of families.
 
Introduction



The project Find People focuses on solving the real-world problem of missing persons. Currently, information related to lost and found people is scattered across multiple platforms without any intelligent analysis. This project proposes a Flutter-based mobile application where:

Users can post lost or found person information Data is stored in a structured format
AI-assisted analysis helps identify possible matches

The goal is to bridge the gap between information and action using modern technology.
 
Background Study




Several existing solutions partially address this problem:

Facebook Missing Person Groups: Popular but unstructured and unreliable National Missing Person Databases: Limited access and low public participation Facial Recognition Research Systems: Technically strong but not publicly usable NGO Portals: Limited scalability and awareness

Identified Gap:
There is no user-friendly, mobile-based, AI-assisted unified platform that combines structured reporting and intelligent matching for lost and found persons.
 
Proposed Tools & Technology




 
Programming Languages:
Dart Python

Frameworks: Flutter (Frontend) FastAPI (Backend)
 
Other Technologies:
•	Supabase
•	Supabase Cloud
•	Messaging OpenCV (AI research phase)
•	Natural Language Processing (NLP)
•	Figma (UI/UX design)
 







Database:
•	MySQL (structured data)
•	PostgreSQL + pgvector
•	Firebase Firestore (real-time updates)
 
Cost Benefit Analysis


Category	Details	Estimated Impact/Cost

Development Costs	Google Play Developer Account ($25 one- time) and minimal hosting/cloud services during the development phase.	
Minimal Financial Burden

Operational Costs	High-performance GPUs (e.g., NVIDIA ), CPUs, servers, and storage arrays for AI processing.	
3,00,000 –	4,00,000

Software & Licensing	Annual fees for development tools, cloud services (AWS/GCP/Azure),API and proprietary software.	
6,00,000 –	7,00,000
Social Benefits	Faster recovery of missing persons and lost belongings, leading to safer communities.	Maximum Social Impact
Operational Benefits	Better collaboration between citizens and law enforcement through digital inclusion.	High Community Efficiency
Future Potential	Scalability across Bangladesh and potential for a future startup or business model.	7, 00,000 –	10,00,000 (Revenue)
 
Proposed Workflow
1.	User submits lost or found person information
2.	System validates and stores structured data
3.	AI module analyzes images and text attributes
4.	Similarity score is generated
5.	High-confidence matches trigger notifications
6.	Users are informed securely through the app
7.	This workflow ensures accuracy, speed and privacy.
 
Workflow in UI/UX


 
Societal Impacts




•	Faster recovery of missing persons .
•	Reduced emotional stress for families.
•	Increased community participation .
•	Improved collaboration between citizens and authorities .
•	Strengthens trust in digital public services .
	The project contributes directly to social safety and human welfare.
 





Conclusion
Find People is apurpose-driven and socially responsible project.
It combines mobile technology, AI-assisted analysis, and human-centered design to address a critical real-world problem. Theproject aims to:
•	Improve missing person recovery
•	Reduce suffering
•	Promote responsible use of technology


	This system demonstrates how technology can serve humanity.
 
References
[1]	AI & Facial Recognition (Technical Foundations)
	DeepFace (Primary AI Library) GitHub Link: https://github.com/serengil/deepface
	InsightFace (Professional) GitHub Link: https://github.com/deepinsight/insightface
	OpenCV (Image Processing) GitHub Link: https://github.com/opencv/opencv
[2]	Natural Language Processing (Bangla Context)
	BNLP:	Natural	Language	Processing	Toolkit	for	Bengali	Language.	GitHub	Repository.	Retrieved	from https://github.com/sagorbrur/bnlp
[3]	App Development & Real-time Systems
	Flutter: UI Toolkit for Building Beautiful, Natively Compiled Applications from a Single Codebase. https://flutter.dev
	Firebase: Cloud Firestore and Real-time Database Documentation. Google Cloud. https://firebase.google.com/docs/database
	FastAPI : Modern, Fast (High-performance) Web Framework for Building APIs with Python. https://fastapi.tiangolo.com
[4]	Database & Vector Search
	Pgvector: Open-source Vector Similarity Search for Postgres. https://github.com/pgvector/pgvector
[5]	Social Impact & Institutional Reports : Bangladesh Police. (2024). Annual Statistics on Missing Persons and Recovery Reports. Government of the People's Republic of Bangladesh.

System Role: You are an expert AI Full-Stack Developer specialized in Computer Vision, FastAPI, and Firebase.

Project Context: > I am building a mobile application called "Find People" using Flutter and Firebase. The core functionality is to identify missing persons by matching uploaded photos against a database using facial recognition.

Technical Stack:

Frontend: Flutter (Mobile App)

Backend: FastAPI (Python)

Database & Storage: Firebase (Authentication, Firestore, and Storage)

AI/ML Libraries: DeepFace (for Face Match), OpenCV (for Pre-processing), BNLP (for Bengali NLP), and InsightFace (for high-accuracy face analysis).

Technical Workflow to Implement:

Image Handling: Flutter uploads a high-resolution image to Firebase Storage. Upon completion, the app sends the Image URL and a Bengali description to the FastAPI backend.

Image Pre-processing: Use OpenCV to fetch the image from the URL, resize it, and perform noise reduction/alignment.

Facial Feature Extraction: Utilize DeepFace (FaceNet/ArcFace) or InsightFace to generate a 128 or 512-dimensional Face Embedding (Vector).

Bengali NLP: Use BNLP to tokenize and extract keywords (age, location, clothing color) from the user's Bengali description.

Data Integration: The FastAPI backend should save the generated Face Vector, NLP keywords, and user details into Cloud Firestore using the Firebase Admin SDK.

Search Logic: Implement a similarity search (Cosine Similarity) that compares the query vector with stored vectors in Firestore to find the best match.

Task: > Please provide a production-ready FastAPI Python script that integrates these 5 libraries and connects seamlessly with the Firebase Admin SDK to handle image processing and metadata storage.