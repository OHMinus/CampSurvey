function Discription(){
    var element = document.getElementById("iframe");
    element.style.display = "block";
    element = document.getElementById("main");
    element.style.display = "none";
    element = document.getElementById("top");
    element.classList.add("onOutline")
}

function Application(){
    var element = document.getElementById("iframe");
    element.style.display = "none";
    element = document.getElementById("main");
    element.style.display = "block";
    element = document.getElementById("top");
    element.classList.remove("onOutline");
}

function Submit(){
    location.href = document.getElementById("submittionTo").innerText;
}

console.log("Insurance JS loaded");
application(); // Initialize to show the application section by default
// Set the iframe source to the detailId content
document.getElementById("iframe").src = document.getElementById("detailId").innerText;
