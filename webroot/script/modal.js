function Cancel(){
    document.getElementById("modal-section").style.display = "none";
}

function ShowModal(){
    document.getElementById("modal-section").style.display = "block";
}

function ChengeHasAllergy(){
    location.href = document.getElementById("chengeTo").innerText
}

document.getElementById("calcel").addEventListener("click",Cancel);
document.getElementById("yes").addEventListener("click",ChengeHasAllergy);
Cancel();